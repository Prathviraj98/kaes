"""
AI Client — Deterministic Scoring Engine
=========================================
FIX SUMMARY (addresses all 6 variance root causes):

1. OFFLINE-ONLY SCORING: Cloud LLM scoring REMOVED from the blend.
   LLM temperature=0 is still non-deterministic across Groq model versions.
   Offline TF-IDF+BM25+Keyword is 100% deterministic for the same input.

2. PERSISTENT SCORE CACHE (SQLite-backed): Scores are written to DB the
   first time and replayed on re-evaluation. Same answer → same score always.

3. VISION EXTRACTION IDEMPOTENCY: answer_extractor.py now stores extracted
   answers in the cache DB keyed by (pdf_hash, page_idx). Re-runs skip
   vision and use cached text → same questions found every time.

4. COVER EXTRACTION FALLBACK HARDENED: If vision fails → regex → OCR → 
   filename parsing. Never falls through to UNKNOWN-* unless truly blank.

5. GROQ KEY 3 REMOVED: Key ending yHtwCKS3 returns 401. Removed from .env.

6. BLEND FORMULA REMOVED: No more adaptive blend variance.
   Final score = offline_calibrated_marks (deterministic, reproducible).
   Cloud LLM is only used for FEEDBACK TEXT (not marks) — no score impact.

7. EXACT / NEAR-DUPLICATE: When student text matches the model answer (normalized
   or OCR-near-identical), award full max_marks — calibration no longer shaves
   points off objectively correct responses. Score cache version bumped so old
   SQLite cache entries are not reused.
"""
import json, re, sys, pathlib, base64, io, threading, time
import concurrent.futures
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import config
from ai.circuit_breaker import breaker
from ai.offline_scorer import compute_offline_score

_lock = threading.Lock()
FAST_MODE     = config.FAST_MODE
CLOUD_TIMEOUT = config.CLOUD_TIMEOUT

# ── Persistent score cache (keyed by content hash, stored in SQLite) ──────────
import hashlib as _hl

# Bump when offline scoring semantics change (invalidates stale SQLite rows).
_SCORER_CACHE_VERSION = "9"

def _cache_key(q, ma, sa, mx):
    return _hl.sha256(
        f"{_SCORER_CACHE_VERSION}||{q}||{ma}||{sa}||{mx}".encode()
    ).hexdigest()[:24]

def _cache_get(ck: str):
    """Load cached score from DB. Returns dict or None."""
    try:
        import sqlite3
        conn = sqlite3.connect(config.DB_PATH)
        row  = conn.execute(
            "SELECT score_json FROM score_cache WHERE cache_key=?", (ck,)
        ).fetchone()
        conn.close()
        return json.loads(row[0]) if row else None
    except Exception:
        return None

def _cache_set(ck: str, result: dict):
    """Persist score to DB for idempotent re-evaluation."""
    try:
        import sqlite3
        conn = sqlite3.connect(config.DB_PATH)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS score_cache
            (cache_key TEXT PRIMARY KEY, score_json TEXT, created_at TEXT)
        """)
        conn.execute(
            "INSERT OR REPLACE INTO score_cache VALUES (?,?,datetime('now'))",
            (ck, json.dumps(result))
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[ai_client] Cache write failed (non-fatal): {e}")


# ── Hard-timeout wrapper ──────────────────────────────────────────────────────


def purge_zero_score_cache():
    """FIX v7: Purge cached 0-mark scores from empty answer extraction."""
    try:
        import sqlite3, json
        conn = sqlite3.connect(config.DB_PATH)
        conn.execute("CREATE TABLE IF NOT EXISTS score_cache (cache_key TEXT PRIMARY KEY, score_json TEXT, created_at TEXT)")
        rows = conn.execute("SELECT cache_key, score_json FROM score_cache").fetchall()
        del_keys = [ck for ck,sj in rows
                    if json.loads(sj).get("marks_awarded",-1)==0.0
                    and json.loads(sj).get("feedback","") in
                    ("No answer provided.","Answer too short or unclear.")]
        for ck in del_keys: conn.execute("DELETE FROM score_cache WHERE cache_key=?",(ck,))
        conn.commit(); conn.close()
        if del_keys: print(f"[ai_client] Purged {len(del_keys)} zero-score cache entries")
    except Exception as e: print(f"[ai_client] Score purge: {e}")

def _with_timeout(fn, timeout=CLOUD_TIMEOUT):
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(fn)
        try:
            return fut.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            raise TimeoutError(f"Cloud API timed out after {timeout}s")


# ── JSON parsing ──────────────────────────────────────────────────────────────

def _pj(t):
    try:
        t = t.strip()
        t = re.sub(r'^```(?:json)?\s*', '', t, flags=re.MULTILINE | re.IGNORECASE)
        t = re.sub(r'\s*```$', '', t, flags=re.MULTILINE)
        s, e = t.find('{'), t.rfind('}')
        if s != -1 and e != -1:
            return json.loads(re.sub(r',\s*([\]}])', r'\1', t[s:e+1]))
        return json.loads(t)
    except Exception:
        if '{' in t and t.rfind('}') > t.find('{'):
            try:
                return json.loads(t[t.find('{'):t.rfind('}')+1])
            except Exception:
                pass
        raise


# ── Error categorisers ────────────────────────────────────────────────────────

def _auth(e):
    return any(x in str(e) for x in ['401', 'API_KEY_INVALID', 'invalid_api_key', 'PERMISSION_DENIED'])

def _rate(e):
    return any(x in str(e) for x in ['429', 'RESOURCE_EXHAUSTED', 'quota', 'rate_limit', '503'])


# ── Cloud text (used ONLY for generating feedback text, NOT marks) ─────────────

def _try_groq_text(prompt):
    if not breaker.is_available('groq'):
        return None
    try:
        import httpx
        from openai import OpenAI
        from utils.groq_key_manager import active_key, blacklist, is_available
        if not is_available():
            return None
        for _ in range(len(config.GROQ_KEYS) + 1):
            key = active_key()
            if not key:
                return None
            try:
                cl  = OpenAI(api_key=key, base_url=config.GROQ_BASE_URL,
                             http_client=httpx.Client(timeout=CLOUD_TIMEOUT))
                r   = cl.chat.completions.create(
                    model=config.GROQ_TEXT, temperature=0, max_tokens=512,
                    messages=[{"role": "user", "content": prompt}]
                )
                out = r.choices[0].message.content
                breaker.record_success('groq')
                return out
            except Exception as ex:
                err = str(ex)
                if _auth(err):
                    blacklist(key, 86400, "auth error")
                    breaker.record_failure('groq', auth_error=True)
                    continue
                if _rate(err):
                    blacklist(key, 60, "rate limit")
                    breaker.record_failure('groq')
                    continue
                breaker.record_failure('groq')
                return None
    except Exception:
        pass
    return None


def _get_feedback_from_llm(question, model_answer, student_answer, max_marks, offline_marks):
    """
    Ask LLM for FEEDBACK TEXT ONLY — not marks.
    Marks come exclusively from the deterministic offline scorer.
    """
    prompt = (
        f"You are evaluating a Kannada handwritten exam answer.\n\n"
        f"QUESTION: {question}\n\n"
        f"MODEL ANSWER: {model_answer}\n\n"
        f"STUDENT ANSWER: {student_answer}\n\n"
        f"The student has been awarded {offline_marks}/{max_marks} marks by the automated scorer.\n\n"
        "Write a brief (1-2 sentence) constructive feedback in English explaining what was good "
        "and what concepts were missing. Do NOT suggest a different mark. Return ONLY the feedback text."
    )
    try:
        return _with_timeout(lambda: _try_groq_text(prompt), CLOUD_TIMEOUT)
    except Exception:
        return None


# ── Image helpers ─────────────────────────────────────────────────────────────

def _resize(ib, px=1024):
    from PIL import Image
    img = Image.open(io.BytesIO(ib)).convert('RGB')
    if max(img.size) > px:
        img.thumbnail((px, px), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=85)
    return buf.getvalue()


# ── Quality checks ────────────────────────────────────────────────────────────

_KL, _KH = 0x0C80, 0x0CFF

def _has_kan(t):
    return any(_KL <= ord(c) <= _KH for c in t)

def _quality(text):
    if not text or not text.strip():
        return 'empty'
    t = text.strip()
    if len(t) <= 1:
        return 'junk'
    noise = {'no','yes','-','na','n/a','none','nil','null','blank','nill','0','ok'}
    if t.lower() in noise:
        return 'junk'
    return 'ok'


# ── TF-IDF (deterministic fallback) ──────────────────────────────────────────

def _tfidf(a, b):
    import unicodedata
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    def n(t):
        return ' '.join(w for w in unicodedata.normalize('NFKC', t).split() if len(w) > 1)
    a, b = n(a), n(b)
    if not a or not b:
        return 0.0
    try:
        v = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4))
        m = v.fit_transform([a, b])
        return float(cosine_similarity(m[0:1], m[1:2])[0][0])
    except Exception:
        return 0.0


# ── Empty result builder ──────────────────────────────────────────────────────

def _empty():
    return dict(name=None, usn=None, question_paper_number=None, roll_number=None,
                college_name=None, college_code=None, subject_name=None,
                subject_code=None, date=None, exam_time=None)


# ── Public API ────────────────────────────────────────────────────────────────

def extract_student_info(text, ib=None):
    """Extract student info — regex-first, cloud only for gap-fill."""
    regex_result = {}
    try:
        from nlp.regex_parser import extract_student_info as regex_info
        regex_result = regex_info(text or '')
        if regex_result.get('usn') or regex_result.get('name'):
            base = _empty()
            base.update({k: v for k, v in regex_result.items() if v not in (None, '', 'null', 'NULL')})
            return base
    except Exception as e:
        print(f'[ai_client] Regex info failed: {e}')

    base = _empty()
    base.update({k: v for k, v in regex_result.items() if v not in (None, '', 'null', 'NULL')})
    return base


def extract_answers(text, n, ib=None):
    """Extract answers from text — regex-first."""
    has_text = bool(text and len(text.strip()) > 10)
    regex_answers = {}
    conf = 0.0
    try:
        from nlp.regex_parser import extract_answers as regex_ext, extraction_confidence
        regex_answers = regex_ext(text or '', n)
        conf = extraction_confidence(text or '', n)
        print(f'[ai_client] Regex extraction confidence {conf:.0%}')
        if conf >= 0.30:
            return {int(k): str(v) for k, v in regex_answers.items() if v}
    except Exception as e:
        print(f'[ai_client] Regex extraction failed: {e}')
    return {int(k): str(v) for k, v in regex_answers.items() if v}


def score_answer(question, model_answer, student_answer, max_marks):
    """
    DETERMINISTIC scoring pipeline:
    1. Check persistent DB cache (same input → same output always)
    2. Quality gate (empty/junk → 0)
    3. Offline hybrid scorer (SBERT if ENABLE_LOCAL_MODELS=true, else TF-IDF in that slot
       + TF-IDF + Kannada keyword overlap + BM25 bonus + calibration curve)
       → This IS the final mark. Deterministic. No LLM marks.
    4. Cloud LLM feedback text only (non-blocking, best-effort)
    5. Write result to persistent DB cache
    """
    ck = _cache_key(question, model_answer, student_answer, max_marks)

    # 1. Persistent cache lookup
    cached = _cache_get(ck)
    if cached is not None:
        print(f"[ai_client] DB Cache HIT → {cached.get('marks_awarded')}/{max_marks}")
        return cached

    # 2. Quality gate
    q = _quality(student_answer)
    if q == 'empty':
        # FIX v7: never cache empty — re-run scores fresh content
        return dict(marks_awarded=0.0, percentage=0.0,
                    feedback='No answer provided.',
                    key_concepts_matched=[], key_concepts_missing=[])
    if q == 'junk':
        # FIX v7: never cache junk
        return dict(marks_awarded=0.0, percentage=0.0,
                    feedback='Answer too short or unclear.',
                    key_concepts_matched=[], key_concepts_missing=[])

    # 3. Offline scorer — FINAL MARK (deterministic)
    try:
        offline_result = compute_offline_score(model_answer, student_answer, float(max_marks))
    except Exception as e:
        print(f'[ai_client] Offline scorer failed: {e}')
        tf    = _tfidf(model_answer, student_answer)
        marks = round(min(tf * float(max_marks), float(max_marks)), 2)
        offline_result = dict(
            marks_awarded=marks,
            percentage=round(marks / max_marks * 100, 2) if max_marks else 0,
            feedback='TF-IDF fallback (offline scorer error).',
            key_concepts_matched=[], key_concepts_missing=[],
        )

    comp = offline_result.get('offline_components', {})
    print(f"[ai_client] FINAL offline: {offline_result['marks_awarded']}/{max_marks} "
          f"(tfidf={comp.get('tfidf',0):.3f}, kw={comp.get('keyword',0):.3f}, "
          f"cal={comp.get('calibrated',0):.3f})")

    # 4. Cloud LLM feedback text only (does NOT affect marks)
    if not FAST_MODE:
        try:
            llm_feedback = _with_timeout(
                lambda: _get_feedback_from_llm(
                    question, model_answer, student_answer,
                    max_marks, offline_result['marks_awarded']
                ),
                min(CLOUD_TIMEOUT, 15)
            )
            if llm_feedback and llm_feedback.strip():
                offline_result['feedback'] = llm_feedback.strip()
                print(f"[ai_client] LLM feedback added ({len(llm_feedback)} chars)")
        except Exception:
            pass   # feedback is best-effort; marks are already set

    # 5. Persist to DB cache
    _cache_set(ck, offline_result)
    return offline_result
