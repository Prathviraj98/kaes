"""
Answer Extractor — Vision extraction with persistent page cache.
FIX: Page-level answer cache (SQLite) keyed by (pdf_sha256, page_idx).
Same PDF → same extracted answers every run. No more vision variance.

Cascade: Groq (3 keys) → Gemini (3 keys) → OpenAI
"""
import sys, pathlib, json, re, time, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))


def _page_cache_key(pdf_bytes: bytes, page_idx: int) -> str:
    """Deterministic cache key: sha256(pdf_content) + page index."""
    h = hashlib.sha256(pdf_bytes).hexdigest()[:20]
    return f"{h}_p{page_idx}"


def _page_cache_get(key: str):
    """Load cached page answers from DB. Returns dict {q_no: text} or None."""
    try:
        import sqlite3, config
        conn = sqlite3.connect(config.DB_PATH)
        row  = conn.execute(
            "SELECT answers_json FROM page_answer_cache WHERE cache_key=?", (key,)
        ).fetchone()
        conn.close()
        return json.loads(row[0]) if row else None
    except Exception:
        return None


def _page_cache_set(key: str, answers: dict):
    """Persist page answers so vision is never called twice for same page."""
    try:
        import sqlite3, config
        conn = sqlite3.connect(config.DB_PATH)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS page_answer_cache
            (cache_key TEXT PRIMARY KEY, answers_json TEXT, created_at TEXT)
        """)
        conn.execute(
            "INSERT OR REPLACE INTO page_answer_cache VALUES (?,?,datetime('now'))",
            (key, json.dumps({str(k): v for k, v in answers.items()}))
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[PageCache] Write failed (non-fatal): {e}")


def _kannada_prompt(n):
    return (
        "This is a Karnataka university exam answer sheet. "
        "Students have written their answers in KANNADA SCRIPT. "
        f"TASK: Transcribe the handwritten Kannada text for questions 1 to {n}. "
        "RULES: DO NOT translate to English. Copy Kannada script EXACTLY as written. "
        "Question numbers are English digits (1, 2, 3...). Answers are Kannada handwriting. "
        "IMPORTANT: Include ALL questions visible on this page, even if handwriting is unclear. "
        "For unclear text, transcribe what you can see — do not skip questions. "
        f'Return ONLY valid JSON with ALL visible questions: {{"1": "ಕನ್ನಡ", "2": "ಉತ್ತರ", ...}} '
        "Return ONLY JSON, no explanation."
    )


def _parse(text, n):
    if not text:
        return {}
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text, flags=re.MULTILINE)
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e <= s:
        return {}
    try:
        raw = json.loads(re.sub(r",\s*([\]}])", r"\1", text[s:e+1]))
        return {int(k): str(v).strip() for k, v in raw.items()
                if str(k).isdigit() and 1 <= int(k) <= n and v and str(v).strip()}
    except Exception:
        return {}


def _validate_kannada(answers):
    """Keep only answers with Kannada Unicode (U+0C80–U+0CFF)."""
    return {k: v for k, v in answers.items()
            if any(0x0C80 <= ord(c) <= 0x0CFF for c in v)}


def _merge(base, extra):
    for k, v in extra.items():
        if k not in base:
            base[k] = v
    return base


def extract_answers_vision(img_bytes: bytes, n: int, page_label: str = "",
                           pdf_bytes: bytes = None, page_idx: int = 0):
    """
    Extract Kannada answers from one page image.
    If pdf_bytes provided: check/write persistent cache first.
    Cache hit → deterministic replay, no vision call needed.
    """
    if not img_bytes:
        return {}

    # ── Persistent cache check ────────────────────────────────────────────────
    cache_key = None
    if pdf_bytes is not None:
        cache_key = _page_cache_key(pdf_bytes, page_idx)
        cached = _page_cache_get(cache_key)
        if cached is not None:
            # Convert string keys back to int
            result = {int(k): v for k, v in cached.items() if v}
            print(f"[AnswerExtract] {page_label}: PAGE CACHE HIT → {len(result)}/{n} answers")
            return result

    p   = _kannada_prompt(n)
    ans = {}

    # ── Tier 1: Groq vision ───────────────────────────────────────────────────
    try:
        from utils.cloud_vision import _call_groq
        print(f"[AnswerExtract] {page_label}: Groq vision...")
        raw = _call_groq(img_bytes, p)
        if raw:
            a = _validate_kannada(_parse(raw, n))
            if a:
                print(f"[AnswerExtract] {page_label}: {len(a)}/{n} via Groq")
                _merge(ans, a)
    except Exception as e:
        print(f"[AnswerExtract] Groq err: {e}")

    # ── Tier 2: Gemini vision (3-key rotation) ────────────────────────────────
    if len(ans) < n:
        try:
            from utils.cloud_vision import _call_gemini
            raw = _call_gemini(img_bytes, p)
            if raw:
                a = _validate_kannada(_parse(raw, n))
                if a:
                    print(f"[AnswerExtract] {page_label}: {len(a)}/{n} via Gemini (gap fill)")
                    _merge(ans, a)
        except Exception as e:
            print(f"[AnswerExtract] Gemini err: {e}")

    # ── Tier 3: OpenAI (last resort, paid) ───────────────────────────────────
    if len(ans) < n:
        try:
            from utils.cloud_vision import _call_openai
            raw = _call_openai(img_bytes, p)
            if raw:
                _merge(ans, _validate_kannada(_parse(raw, n)))
        except Exception as e:
            print(f"[AnswerExtract] OpenAI err: {e}")

    # ── Single retry on brief cooldown ───────────────────────────────────────
    if not ans:
        try:
            import utils.cloud_vision as cv
            now   = time.time()
            waits = [u - now for u in cv._rate_limited_until.values() if u > now]
            wait  = min(waits) if waits else 0
            if 0 < wait <= 65:
                print(f"[AnswerExtract] {page_label}: cooldown {int(wait)}s — retry...")
                time.sleep(wait + 2)
                from utils.cloud_vision import _call_groq
                raw = _call_groq(img_bytes, p)
                if raw:
                    _merge(ans, _validate_kannada(_parse(raw, n)))
        except Exception:
            pass

    if ans:
        print(f"[AnswerExtract] {page_label}: {len(ans)}/{n} Kannada answers extracted")
        # ── Persist to page cache ─────────────────────────────────────────
        if cache_key:
            _page_cache_set(cache_key, ans)
            print(f"[AnswerExtract] {page_label}: cached to DB (key={cache_key[:16]}...)")
    else:
        print(f"[AnswerExtract] {page_label}: all tiers exhausted — 0/{n}")

    return ans
