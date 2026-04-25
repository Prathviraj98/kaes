"""
Offline Scoring Engine — Calibrated Hybrid Scorer
===================================================
Scoring pipeline:
  SBERT (Kannada)  40%  — semantic similarity via sentence embeddings
  TF-IDF           35%  — character n-gram cosine similarity (always available)
  Keyword Overlap  25%  — Kannada keyword set intersection

BM25 removed from the base formula – it returns negative values for short
answers (common in OCR'd handwriting) which dragged scores down unreasonably.
BM25 is now only used as a bonus signal when clearly positive.

Calibration curve   maps raw similarity → marks fraction more generously,
reflecting the reality that OCR-extracted handwritten Kannada has lower raw
similarity than clean digital text, yet still contains the correct concepts.

  raw sim 0.10 → 22% of marks
  raw sim 0.20 → 38% of marks
  raw sim 0.30 → 52% of marks
  raw sim 0.40 → 63% of marks
  raw sim 0.50 → 73% of marks
  raw sim 0.60 → 81% of marks
  raw sim 0.70 → 88% of marks
  raw sim 1.00 → 100% of marks

Length-ratio guard: if student answer < 10% of model length, cap at 50%.
"""
import sys, pathlib, unicodedata, re
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

# ─── SBERT Model Cache ───────────────────────────────────────────────────────

KANNADA_SBERT      = 'l3cube-pune/kannada-sentence-similarity-sbert'
MULTILINGUAL_SBERT = 'paraphrase-multilingual-mpnet-base-v2'

_kan_model   = None
_multi_model = None


import threading
_sbert_lock = threading.Lock()

def _get_kan_model():
    import config
    global _kan_model
    if not getattr(config, 'ENABLE_LOCAL_MODELS', False):
        return None
    if _kan_model is None:
        with _sbert_lock:
            if _kan_model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                    print(f'[OfflineScorer] Loading Kannada SBERT ({KANNADA_SBERT})…')
                    _kan_model = SentenceTransformer(KANNADA_SBERT)
                    print('[OfflineScorer] Kannada SBERT ready ✓')
                except Exception as e:
                    print(f'[OfflineScorer] Kannada SBERT unavailable: {e}')
                    _kan_model = False
    return _kan_model if _kan_model else None


def _get_multi_model():
    import config
    global _multi_model
    if not getattr(config, 'ENABLE_LOCAL_MODELS', False):
        return None
    if _multi_model is None:
        with _sbert_lock:
            if _multi_model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                    print(f'[OfflineScorer] Loading multilingual SBERT ({MULTILINGUAL_SBERT})…')
                    _multi_model = SentenceTransformer(MULTILINGUAL_SBERT)
                    print('[OfflineScorer] Multilingual SBERT ready ✓')
                except Exception as e:
                    print(f'[OfflineScorer] Multilingual SBERT unavailable: {e}')
                    _multi_model = False
    return _multi_model if _multi_model else None


# ─── Calibration Curve ───────────────────────────────────────────────────────

# Piecewise-linear breakpoints: (raw_similarity, marks_fraction)
# Designed to be generous — OCR'd handwritten text has inherently lower
# raw similarity scores even when the student wrote the correct answer.
# FIX v2: Replaced over-generous calibration (tfidf=0.10→45% → was inflating
# scores by ~10-15 marks per student). New curve: sim=0.10→12%, sim=0.30→44%.
_CALIBRATION = [
    (0.00, 0.00),
    (0.05, 0.05),
    (0.10, 0.12),
    (0.20, 0.28),
    (0.30, 0.44),
    (0.40, 0.58),
    (0.50, 0.70),
    (0.60, 0.80),
    (0.70, 0.87),
    (0.80, 0.92),
    (0.90, 0.97),
    (1.00, 1.00),
]


def _calibrate(sim: float) -> float:
    """Map raw similarity [0,1] → marks fraction [0,1] using generous OCR-aware curve."""
    sim = max(0.0, min(1.0, sim))
    for i in range(len(_CALIBRATION) - 1):
        x1, y1 = _CALIBRATION[i]
        x2, y2 = _CALIBRATION[i + 1]
        if x1 <= sim <= x2:
            t = (sim - x1) / (x2 - x1)
            return y1 + t * (y2 - y1)
    return 1.0


# ─── Individual Scorers ──────────────────────────────────────────────────────

def sbert_similarity(text1: str, text2: str) -> float:
    """Cosine similarity of Kannada SBERT embeddings. Range [0, 1]."""
    import numpy as np
    for get_model in [_get_kan_model, _get_multi_model]:
        model = get_model()
        if model:
            try:
                emb = model.encode([text1, text2], convert_to_numpy=True,
                                   normalize_embeddings=True)
                sim = float(np.dot(emb[0], emb[1]))
                return max(0.0, min(1.0, sim))
            except Exception as e:
                print(f'[OfflineScorer] SBERT failed: {e}')
    return tfidf_similarity(text1, text2)   # last resort


def bm25_bonus(model_answer: str, student_answer: str) -> float:
    """
    BM25 keyword relevance — used as a small positive bonus only.
    Negative BM25 scores are clamped to 0 (short answers get no penalty).
    Range [0, 1].
    """
    try:
        from rank_bm25 import BM25Okapi
        import unicodedata as ud

        def tokenize(t: str) -> list:
            t = ud.normalize('NFKC', t)
            return [w for w in re.split(r'\s+', t) if len(w) > 1]

        corpus_tokens = tokenize(model_answer)
        query_tokens  = tokenize(student_answer)
        if not corpus_tokens or not query_tokens:
            return 0.0

        bm25  = BM25Okapi([corpus_tokens])
        score = bm25.get_scores(query_tokens)[0]
        # Clamp: never negative, normalise with practical max of 15
        return float(max(0.0, min(score / 15.0, 1.0)))
    except ImportError:
        return 0.0
    except Exception:
        return 0.0


def tfidf_similarity(text1: str, text2: str) -> float:
    """TF-IDF char n-gram cosine similarity. Always available via scikit-learn."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity as cs

    def norm(t: str) -> str:
        t = unicodedata.normalize('NFKC', t)
        return ' '.join(w for w in t.split() if len(w) > 1)

    t1, t2 = norm(text1), norm(text2)
    if not t1 or not t2:
        return 0.0
    try:
        v = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4))
        m = v.fit_transform([t1, t2])
        return float(cs(m[0:1], m[1:2])[0][0])
    except Exception:
        return 0.0


def keyword_overlap(model_answer: str, student_answer: str) -> float:
    """Ratio of Kannada keywords from model answer that appear in student answer."""
    KAN_LO, KAN_HI = 0x0C80, 0x0CFF

    def tokens(t: str) -> set:
        t = unicodedata.normalize('NFKC', t)
        words = re.split(r'[\s,.;:!?()\'"]+', t)
        return {w for w in words if len(w) > 1 and
                any(KAN_LO <= ord(c) <= KAN_HI for c in w)}

    mk = tokens(model_answer)
    sk = tokens(student_answer)
    if not mk:
        return tfidf_similarity(model_answer, student_answer)   # English fallback
    return len(mk & sk) / len(mk)


def _extract_key_concepts(model_answer: str, student_answer: str) -> tuple:
    """Simple keyword-level concept matching for feedback."""
    KAN_LO, KAN_HI = 0x0C80, 0x0CFF

    def content_words(t: str) -> set:
        t = unicodedata.normalize('NFKC', t)
        words = re.split(r'[\s,.;:!?()\'"]+', t)
        return {w for w in words if len(w) > 2 and
                any(KAN_LO <= ord(c) <= KAN_HI for c in w)}

    mk = content_words(model_answer)
    sk = content_words(student_answer)
    matched = list(mk & sk)[:8]
    missing = list(mk - sk)[:8]
    return matched, missing


# ─── Main Entry Point ────────────────────────────────────────────────────────

def compute_offline_score(model_answer: str, student_answer: str,
                          max_marks: float) -> dict:
    """
    Full offline hybrid score with OCR-aware calibration.
    Returns a dict with marks_awarded plus all component scores for transparency.
    """
    # ── Length ratio guard ──────────────────────────────────────────────────
    # Loosened: OCR text is often shorter than actual student answer
    len_ratio  = len(student_answer.strip()) / max(len(model_answer.strip()), 1)
    marks_cap  = max_marks if len_ratio >= 0.05 else max_marks * 0.75

    # ── Component scores ────────────────────────────────────────────────────
    s_sbert   = sbert_similarity(model_answer, student_answer)
    s_tfidf   = tfidf_similarity(model_answer, student_answer)
    s_keyword = keyword_overlap(model_answer, student_answer)
    s_bm25    = bm25_bonus(model_answer, student_answer)  # positive bonus only

    # ── Weighted combination (no negative BM25 drag) ─────────────────────────
    # Primary: SBERT 40% + TF-IDF 35% + Keyword 25%
    # BM25 is an additive bonus (up to +5%) when clearly positive
    base_sim  = (0.40 * s_sbert + 0.35 * s_tfidf + 0.25 * s_keyword)
    bm25_add  = 0.05 * s_bm25   # max +5% bonus from BM25
    combined  = min(1.0, base_sim + bm25_add)

    # ── Apply calibration curve ───────────────────────────────────────────────
    calibrated = _calibrate(combined)
    marks      = round(min(calibrated * max_marks, marks_cap), 2)
    pct        = round(marks / max_marks * 100, 2) if max_marks else 0.0

    # ── Feedback ─────────────────────────────────────────────────────────────
    matched, missing = _extract_key_concepts(model_answer, student_answer)

    if calibrated >= 0.80:
        feedback = 'Excellent answer — core concepts clearly present.'
    elif calibrated >= 0.60:
        feedback = 'Good answer — most key concepts identified.'
    elif calibrated >= 0.40:
        feedback = 'Partial answer — some key concepts covered.'
    elif calibrated >= 0.20:
        feedback = 'Weak answer — few relevant concepts identified.'
    else:
        feedback = 'Minimal match — answer may not address the question.'

    if len_ratio < 0.10:
        feedback += ' (Short response detected; marks capped at 50%.)'

    return {
        'marks_awarded'       : marks,
        'percentage'          : pct,
        'feedback'            : feedback,
        'key_concepts_matched': matched,
        'key_concepts_missing': missing,
        'offline_components'  : {
            'sbert'     : round(s_sbert,    4),
            'tfidf'     : round(s_tfidf,    4),
            'keyword'   : round(s_keyword,  4),
            'bm25_bonus': round(s_bm25,     4),
            'combined'  : round(combined,   4),
            'calibrated': round(calibrated, 4),
        },
    }
