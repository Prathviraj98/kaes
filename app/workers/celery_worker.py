"""
celery_worker.py — Async Celery task queue for production scale
Run: celery -A celery_worker worker --concurrency=4 --loglevel=info
Monitor: celery -A celery_worker flower --port=5555
"""
from celery import Celery
from loguru import logger

celery_app = Celery(
    "kannada_eval",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/1",
    include=["celery_worker"]
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=86400,        # 24h
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "celery_worker.evaluate_sheet": {"queue": "evaluation"},
        "celery_worker.batch_evaluate": {"queue": "batch"}
    }
)

@celery_app.task(bind=True, name="celery_worker.evaluate_sheet",
                 max_retries=3, default_retry_delay=10)
def evaluate_sheet(self, pdf_path: str, answer_key_path: str,
                   scoring_mode: str = "hybrid") -> dict:
    """Celery task: evaluate one answer sheet."""
    try:
        from pipeline import EvaluationPipeline
        from config import settings
        settings.SCORING_MODE = scoring_mode
        pipe = EvaluationPipeline()
        pipe.load_answer_key(answer_key_path)
        result = pipe.evaluate_pdf(pdf_path)
        logger.info(f"Task {self.request.id} done: {result.get('percentage')}%")
        return result
    except Exception as exc:
        logger.error(f"Task {self.request.id} failed: {exc}")
        raise self.retry(exc=exc)

@celery_app.task(bind=True, name="celery_worker.batch_evaluate")
def batch_evaluate(self, pdf_paths: list, answer_key_path: str,
                   scoring_mode: str = "hybrid") -> list:
    """Celery task: evaluate a batch of sheets."""
    from celery import group
    tasks = group(evaluate_sheet.s(p, answer_key_path, scoring_mode)
                  for p in pdf_paths)
    return tasks.apply_async()
