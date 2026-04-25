"""
Kannada Text Preprocessor
===========================
Pipeline:
  1. NFKC Unicode normalisation        — canonical Kannada character forms
  2. Kannada numeral → Arabic mapping  — for question number detection
  3. IndicNLP tokenisation             — correct Kannada word splitting
     (falls back to whitespace split if indicnlp not installed)
  4. Stop word removal                 — common Kannada function words
"""
import unicodedata
import re

# Kannada numeral → Arabic
_KAN_DIGITS = {
    '\u0CE6': '0', '\u0CE7': '1', '\u0CE8': '2', '\u0CE9': '3', '\u0CEA': '4',
    '\u0CEB': '5', '\u0CEC': '6', '\u0CED': '7', '\u0CEE': '8', '\u0CEF': '9',
}

# Common Kannada stop words (function words, pronouns, particles)
_STOPWORDS = {
    'ಮತ್ತು', 'ಅಥವಾ', 'ಆದರೆ', 'ಇದು', 'ಅದು', 'ಅವರು', 'ಅವಳು', 'ಅವನು',
    'ಇಲ್ಲ', 'ಇಲ್ಲಿ', 'ಅಲ್ಲಿ', 'ಹಾಗೂ', 'ಒಂದು', 'ಕೆಲವು', 'ಅನೇಕ',
    'ಇದರ', 'ಅದರ', 'ಇಂದ', 'ಅಂದು', 'ಈ', 'ಆ', 'ಆಗ', 'ಇದಕ್ಕೆ', 'ಏಕೆಂದರೆ',
    'ಒಂದೇ', 'ಮೊದಲ', 'ನಂತರ', 'ಮೇಲೆ', 'ಕೆಳಗೆ', 'ಮೊದಲು', 'ನಾವು',
    'ನೀವು', 'ನೀನು', 'ನಾನು', 'ಅವರಿಗೆ', 'ಇವರು', 'ಅವರಿಂದ',
}

_indicnlp_available = None


def _check_indicnlp():
    global _indicnlp_available
    if _indicnlp_available is None:
        try:
            from indicnlp.tokenize import indic_tokenize  # noqa: F401
            _indicnlp_available = True
        except ImportError:
            _indicnlp_available = False
    return _indicnlp_available


def normalize(text: str) -> str:
    """NFKC normalisation + Kannada numeral mapping."""
    text = unicodedata.normalize('NFKC', text)
    for k, v in _KAN_DIGITS.items():
        text = text.replace(k, v)
    return text


def tokenize(text: str) -> list[str]:
    """Tokenise Kannada text via IndicNLP or fallback to whitespace split."""
    text = normalize(text)
    if _check_indicnlp():
        try:
            from indicnlp.tokenize import indic_tokenize
            return indic_tokenize.trivial_tokenize(text, lang='kn')
        except Exception:
            pass
    # Fallback: split on whitespace and punctuation
    return [w for w in re.split(r'[\s,.;:!?()\'"]+', text) if len(w) > 1]


def remove_stopwords(tokens: list[str]) -> list[str]:
    """Remove common Kannada stop words."""
    return [t for t in tokens if t not in _STOPWORDS]


def preprocess(text: str) -> str:
    """Full pipeline → normalised text, ready for similarity scoring."""
    tokens = remove_stopwords(tokenize(text))
    return ' '.join(tokens)
