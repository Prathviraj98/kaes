"""
tests/test_pipeline.py — Unit tests for the evaluation pipeline
Run: pytest tests/ -v
"""
import pytest, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))

# ── Scorer unit tests ─────────────────────────────────────────────────────────
def test_keyword_scorer_full_match():
    from app.core.scorer import KeywordScorer
    scorer   = KeywordScorer()
    keywords = ["cpu", "ಮೆದುಳು", "ಮೆಮೊರಿ", "ಸೂಚನೆ", "ಲೆಕ್ಕಾಚಾರ"]
    ans      = "CPU ಮೆದುಳಿನಂತೆ ಮೆಮೊರಿ ಸೂಚನೆ ಲೆಕ್ಕಾಚಾರ ನಿರ್ವಹಿಸುತ್ತದೆ"
    result   = scorer.score(ans, "", keywords, 5, 1)
    assert result.marks_awarded == 5.0
    assert result.percentage == 100.0

def test_keyword_scorer_partial_match():
    from app.core.scorer import KeywordScorer
    scorer   = KeywordScorer()
    keywords = ["cpu", "ಮೆದುಳು", "ಮೆಮೊರಿ", "ಸೂಚನೆ", "ಲೆಕ್ಕಾಚಾರ"]
    ans      = "CPU ಮೆದುಳಿನಂತೆ ಕಾರ್ಯ ಮಾಡುತ್ತದೆ"
    result   = scorer.score(ans, "", keywords, 5, 1)
    assert 0 < result.marks_awarded < 5.0

def test_keyword_scorer_no_match():
    from app.core.scorer import KeywordScorer
    scorer   = KeywordScorer()
    keywords = ["cpu", "ಮೆದುಳು", "ಮೆಮೊರಿ"]
    result   = scorer.score("ಏನೂ ಇಲ್ಲ", "", keywords, 5, 1)
    assert result.marks_awarded == 1.0  # 20% floor

def test_score_result_to_dict():
    from app.core.scorer import ScoreResult
    r = ScoreResult(question_no=1, max_marks=5, marks_awarded=4.0,
                    percentage=80.0, method="keyword_match")
    d = r.to_dict()
    assert d["question_no"] == 1
    assert d["marks_awarded"] == 4.0
    assert d["method"] == "keyword_match"

# ── Parser unit tests ─────────────────────────────────────────────────────────
def test_answer_parser_with_markers():
    from app.core.answer_parser import KannadaAnswerParser
    parser = KannadaAnswerParser()
    text   = "1. ಮೊದಲ ಉತ್ತರ ಇಲ್ಲಿದೆ\n2. ಎರಡನೆ ಉತ್ತರ\n3. ಮೂರನೆ ಉತ್ತರ"
    result = parser.parse(text, 3)
    assert 1 in result
    assert 2 in result
    assert 3 in result

def test_answer_parser_missing_question():
    from app.core.answer_parser import KannadaAnswerParser
    parser = KannadaAnswerParser()
    result = parser.parse("1. ಉತ್ತರ ಒಂದು", 3)
    assert result.get(2) == "" or result.get(2) is not None

# ── Front page parser tests ───────────────────────────────────────────────────
def test_front_page_parser():
    from app.core.ocr_engine import FrontPageParser
    parser = FrontPageParser()
    text   = "Name: Virat\nUSN: 1MS30MC002\nRoll No: 786003\nCollege Name: MSRIT\nDate: 011026"
    meta   = parser.parse(text)
    assert meta["name"] == "Virat"
    assert meta["usn"]  == "1MS30MC002"

# ── Grade scale tests ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("pct,expected", [
    (95, "A+"), (85, "A"), (70, "B"), (55, "C"), (40, "F")
])
def test_grade_scale(pct, expected):
    GRADE_SCALE = [(90,"A+"), (80,"A"), (65,"B"), (50,"C"), (0,"F")]
    grade = next(g for t, g in GRADE_SCALE if pct >= t)
    assert grade == expected
