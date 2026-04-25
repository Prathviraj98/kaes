"""
pipeline.py — End-to-end evaluation pipeline orchestrator
"""
import csv, json
from pathlib import Path
from datetime import datetime
from typing import List, Optional
from loguru import logger

from ocr_engine import KannadaOCREngine, FrontPageParser
from answer_parser import KannadaAnswerParser
from scorer import KeywordScorer, LLMSemanticScorer, HybridScorer, ScoreResult
from config import settings

class EvaluationPipeline:
    """
    Full pipeline:
    PDF → OCR → Front Page Parse → Answer Segment → Score → Report
    """

    GRADE_SCALE = [(90,"A+"), (80,"A"), (65,"B"), (50,"C"), (0,"F")]

    def __init__(self):
        self.ocr    = KannadaOCREngine(engine=settings.OCR_ENGINE)
        self.parser = KannadaAnswerParser()
        self.fp     = FrontPageParser()
        self._init_scorer()
        self.answer_key = []
        logger.info("EvaluationPipeline initialized")

    def _init_scorer(self):
        mode = settings.SCORING_MODE
        if mode == "llm_semantic":
            self.scorer = LLMSemanticScorer(api_key=settings.GEMINI_API_KEY)
        elif mode == "hybrid":
            llm = LLMSemanticScorer(api_key=settings.GEMINI_API_KEY)
            self.scorer = HybridScorer(llm_scorer=llm)
        else:
            self.scorer = KeywordScorer()
        logger.info(f"Scorer mode: {mode}")

    def load_answer_key(self, csv_path: str):
        """Load model answers from CSV."""
        with open(csv_path, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                self.answer_key.append({
                    "question_no":  int(row["question_no"]),
                    "question":     row["question"],
                    "model_answer": row["model_answer"],
                    "max_marks":    int(row["max_marks"]),
                    "keywords":     row.get("keywords", "").split("|")
                })
        self.total_marks = sum(q["max_marks"] for q in self.answer_key)
        logger.info(f"Loaded {len(self.answer_key)} questions. Total marks: {self.total_marks}")

    def evaluate_pdf(self, pdf_path: str) -> dict:
        """Evaluate one student PDF. Returns full result dict."""
        logger.info(f"Evaluating: {pdf_path}")
        # 1. OCR
        ocr_out  = self.ocr.extract_from_pdf(pdf_path)
        # 2. Parse front page
        meta     = self.fp.parse(ocr_out["front_page_text"])
        # 3. Segment answers
        answers  = self.parser.parse(ocr_out["answer_pages_text"],
                                     len(self.answer_key))
        # 4. Score each answer
        scored   = []
        total    = 0.0
        for q in self.answer_key:
            qno    = q["question_no"]
            s_ans  = answers.get(qno, "")
            result = self._score_one(s_ans, q)
            scored.append({**result.to_dict(), "student_answer": s_ans})
            total += result.marks_awarded

        total    = round(total, 1)
        pct      = round(total / self.total_marks * 100, 1)
        grade    = next(g for t, g in self.GRADE_SCALE if pct >= t)

        return {
            "pdf_path":    pdf_path,
            "student":     meta,
            "total_marks": total,
            "max_total":   self.total_marks,
            "percentage":  pct,
            "grade":       grade,
            "answers":     scored,
            "evaluated_at": datetime.utcnow().isoformat()
        }

    def _score_one(self, student_ans: str, q: dict) -> ScoreResult:
        """Route to correct scorer."""
        if hasattr(self.scorer, "score"):
            try:
                if isinstance(self.scorer, KeywordScorer):
                    return self.scorer.score(
                        student_ans, q["model_answer"],
                        q["keywords"], q["max_marks"], q["question_no"])
                elif hasattr(self.scorer, "kw"):  # HybridScorer
                    return self.scorer.score(
                        student_ans, q["model_answer"], q["keywords"],
                        q["question"], q["max_marks"], q["question_no"])
                else:
                    return self.scorer.score(
                        student_ans, q["model_answer"],
                        q["question"], q["max_marks"], q["question_no"])
            except Exception as e:
                logger.error(f"Scoring failed Q{q['question_no']}: {e}")
                from scorer import ScoreResult
                return ScoreResult(q["question_no"], q["max_marks"], 0.0, 0.0,
                                   "error", llm_feedback=str(e))

    def evaluate_batch(self, pdf_paths: List[str]) -> List[dict]:
        """Evaluate multiple PDFs and return all results."""
        results = []
        for p in pdf_paths:
            try:
                results.append(self.evaluate_pdf(p))
            except Exception as e:
                logger.error(f"Failed {p}: {e}")
                results.append({"pdf_path": p, "error": str(e)})
        return results

    def save_results(self, results: List[dict], out_dir: str = "results"):
        """Save JSON + CSV reports."""
        out = Path(out_dir)
        out.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        # JSON
        json_path = out / f"evaluation_{ts}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        # Summary CSV
        csv_path = out / f"summary_{ts}.csv"
        fields = ["student_name","roll_no","usn","total_marks",
                  "max_total","percentage","grade","evaluated_at"]
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in results:
                row = {**r.get("student", {}), **r}
                w.writerow(row)
        logger.info(f"Results saved to {out_dir}/")
        return {"json": str(json_path), "csv": str(csv_path)}
