"""
answer_parser.py — Segment OCR text into per-question answers
"""
import re
from typing import Dict, Optional
from loguru import logger

class KannadaAnswerParser:
    """
    Splits raw OCR text from answer pages into individual question answers.
    Strategy: detect question number markers (1. 2. Q1 Q2 ೧ ೨ etc.)
    """

    # Matches: 1. | 1) | Q1 | Q1. | ೧. | ೧)
    Q_PATTERN = re.compile(
        r"(?:(?:^|\n)\s*(?:Q|ಪ್ರ)?\s*([1-9][0-9]?)\s*[.):\-]\s*)",
        re.MULTILINE
    )

    # Kannada numeral map
    KAN_NUMS = {"೧":"1","೨":"2","೩":"3","೪":"4","೫":"5",
                "೬":"6","೭":"7","೮":"8","೯":"9","೧೦":"10"}

    def parse(self, ocr_text: str, num_questions: int) -> Dict[int, str]:
        """
        Returns dict: {question_number: student_answer_text}
        """
        # Normalize Kannada numerals
        for kan, arab in self.KAN_NUMS.items():
            ocr_text = ocr_text.replace(kan, arab)

        splits = self.Q_PATTERN.split(ocr_text)
        answers: Dict[int, str] = {}

        if len(splits) > 1:
            # splits[0] = text before Q1, then alternating: qno, answer_text
            for i in range(1, len(splits), 2):
                try:
                    qno = int(splits[i])
                    ans = splits[i+1].strip() if i+1 < len(splits) else ""
                    if 1 <= qno <= num_questions:
                        answers[qno] = self._clean_answer(ans)
                except (ValueError, IndexError):
                    continue
        else:
            # Fallback: equal-split heuristic
            logger.warning("Question markers not found — using equal-split fallback")
            answers = self._equal_split_fallback(ocr_text, num_questions)

        # Fill missing questions
        for qno in range(1, num_questions + 1):
            if qno not in answers:
                answers[qno] = ""
                logger.warning(f"No answer detected for Q{qno}")

        return answers

    def _clean_answer(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _equal_split_fallback(self, text: str, n: int) -> Dict[int, str]:
        chunk = max(1, len(text) // n)
        return {i+1: text[i*chunk:(i+1)*chunk].strip() for i in range(n)}
