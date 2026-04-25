"""
Kannada-Specific Semantic Scorer
==================================
Uses sentence-transformers with the Kannada SBERT model
  Model: l3cube-pune/kannada-sentence-similarity-sbert
  → Fine-tuned specifically for Kannada sentence similarity
  → 768-dim embeddings, cosine similarity
  → Downloads automatically on first use (~400MB)

Fallback chain:
  1. Kannada SBERT (l3cube-pune/kannada-sentence-similarity-sbert)
  2. Multilingual SBERT (paraphrase-multilingual-mpnet-base-v2)
  3. TF-IDF char n-grams (sklearn — always available)
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

_kan_model = None    # lazy-loaded — only downloaded once
_multi_model = None

KANNADA_SBERT  = 'l3cube-pune/kannada-sentence-similarity-sbert'
MULTILINGUAL_SBERT = 'paraphrase-multilingual-mpnet-base-v2'


def _get_kan_model():
    import config
    global _kan_model
    if not getattr(config, 'ENABLE_LOCAL_MODELS', False):
        return None
    if _kan_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            print(f"[Scorer] Loading Kannada SBERT ({KANNADA_SBERT})...")
            _kan_model = SentenceTransformer(KANNADA_SBERT)
            print("[Scorer] Kannada SBERT ready ✓")
        except Exception as e:
            print(f"[Scorer] Kannada SBERT unavailable: {e}")
            _kan_model = False
    return _kan_model if _kan_model else None


def _get_multi_model():
    import config
    global _multi_model
    if not getattr(config, 'ENABLE_LOCAL_MODELS', False):
        return None
    if _multi_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            print(f"[Scorer] Loading multilingual SBERT ({MULTILINGUAL_SBERT})...")
            _multi_model = SentenceTransformer(MULTILINGUAL_SBERT)
            print("[Scorer] Multilingual SBERT ready ✓")
        except Exception as e:
            print(f"[Scorer] Multilingual SBERT unavailable: {e}")
            _multi_model = False
    return _multi_model if _multi_model else None


def sbert_similarity(text1: str, text2: str) -> float:
    """
    Compute semantic similarity using best available Kannada model.
    Returns float in [0, 1].
    """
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
                print(f"[Scorer] SBERT similarity failed: {e}")

    # Final fallback: TF-IDF
    return tfidf_similarity(text1, text2)


def tfidf_similarity(text1: str, text2: str) -> float:
    """TF-IDF char n-gram cosine similarity (always available via sklearn)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity as cs
    import unicodedata

    def norm(t):
        t = unicodedata.normalize('NFKC', t)
        return ' '.join(w for w in t.split() if len(w) > 1)

    t1, t2 = norm(text1), norm(text2)
    if not t1.strip() or not t2.strip(): return 0.0
    try:
        v = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4))
        m = v.fit_transform([t1, t2])
        return float(cs(m[0:1], m[1:2])[0][0])
    except Exception:
        return 0.0


def keyword_overlap(model_answer: str, student_answer: str) -> float:
    """
    Simple keyword overlap ratio for Kannada.
    Splits on spaces + punctuation and checks how many
    model-answer keywords appear in student answer.
    """
    import re, unicodedata
    KAN_LO, KAN_HI = 0x0C80, 0x0CFF

    def tokens(t):
        t = unicodedata.normalize('NFKC', t)
        words = re.split(r'[\s,.;:!?()'"]+', t)
        return set(w for w in words if len(w) > 1 and
                   any(KAN_LO <= ord(c) <= KAN_HI for c in w))

    mk = tokens(model_answer)
    sk = tokens(student_answer)
    if not mk: return 0.0
    return len(mk & sk) / len(mk)


def compute_score(model_answer: str, student_answer: str,
                  max_marks: float) -> dict:
    """
    Hybrid scoring: SBERT (50%) + Keyword overlap (20%) + TF-IDF (10%) + LLM (20%)
    Returns marks_awarded and component scores for transparency.
    """
    sbert   = sbert_similarity(model_answer, student_answer)
    keyword = keyword_overlap(model_answer, student_answer)
    tfidf   = tfidf_similarity(model_answer, student_answer)

    # Combined similarity (before LLM)
    combined = (0.60 * sbert) + (0.25 * keyword) + (0.15 * tfidf)
    return {
        'sbert_sim'    : round(sbert,   4),
        'keyword_sim'  : round(keyword, 4),
        'tfidf_sim'    : round(tfidf,   4),
        'combined_sim' : round(combined, 4),
    }
