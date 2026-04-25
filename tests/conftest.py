"""tests/conftest.py — Pytest configuration and shared fixtures"""
import pytest, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "app"))

@pytest.fixture
def sample_answer_key():
    return [
        {"question_no": 1, "question": "CPU ಕಾರ್ಯ?",
         "model_answer": "CPU ಮೆದುಳಿನಂತೆ ಕಾರ್ಯ ನಿರ್ವಹಿಸುತ್ತದೆ",
         "max_marks": 5, "keywords": ["cpu","ಮೆದುಳು","ಮೆಮೊರಿ","ಸೂಚನೆ","ಲೆಕ್ಕಾಚಾರ"]},
        {"question_no": 2, "question": "ದ್ಯುತಿಸಂಶ್ಲೇಷಣೆ?",
         "model_answer": "ಹಸಿರು ಸಸ್ಯ ಸೂರ್ಯ ನೀರು CO2 ಆಹಾರ",
         "max_marks": 10, "keywords": ["ಹಸಿರು","ಸಸ್ಯ","ಸೂರ್ಯ","ನೀರು","ಆಮ್ಲಜನಕ"]},
    ]

@pytest.fixture
def sample_student_answer():
    return {
        1: "CPU ಕಂಪ್ಯೂಟರ್ ಮೆದುಳಿನಂತೆ ಮೆಮೊರಿ ಸೂಚನೆ ಲೆಕ್ಕಾಚಾರ.",
        2: "ಹಸಿರು ಸಸ್ಯ ಸೂರ್ಯ ಬೆಳಕು ನೀರು CO2 ಆಹಾರ ಆಮ್ಲಜನಕ."
    }
