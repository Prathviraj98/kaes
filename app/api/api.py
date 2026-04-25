"""
api.py — Production FastAPI REST API for Kannada Answer Sheet Evaluation
Run: uvicorn api:app --host 0.0.0.0 --port 8000 --workers 4
"""
import os, uuid, shutil
from pathlib import Path
from typing import List, Optional
from datetime import datetime
from fastapi import (FastAPI, UploadFile, File, Form, HTTPException,
                     BackgroundTasks, Depends, status)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from loguru import logger

app = FastAPI(
    title="Kannada Answer Sheet Evaluation API",
    description="Production-level AI evaluation of Kannada handwritten answer sheets",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads");  UPLOAD_DIR.mkdir(exist_ok=True)
RESULTS_DIR= Path("results");  RESULTS_DIR.mkdir(exist_ok=True)

# In-memory job store (replace with Redis in production)
job_store: dict = {}

# ── Pydantic Schemas ──────────────────────────────────────────────────────────
class JobStatus(BaseModel):
    job_id: str
    status: str              # queued | processing | done | error
    created_at: str
    student_name: Optional[str] = None
    total_marks: Optional[float] = None
    percentage: Optional[float] = None
    grade: Optional[str] = None
    error: Optional[str] = None

class BatchJobResponse(BaseModel):
    batch_id: str
    job_ids: List[str]
    total_files: int
    message: str

class EvaluationSummary(BaseModel):
    student_name: str
    roll_no: str
    usn: str
    total_marks: float
    max_total: int
    percentage: float
    grade: str
    answers: List[dict]

# ── Background Tasks ──────────────────────────────────────────────────────────
def run_evaluation(job_id: str, pdf_path: str, answer_key_path: str,
                   scoring_mode: str = "hybrid"):
    """Background task: OCR → segment → score → store result."""
    job_store[job_id]["status"] = "processing"
    try:
        # Lazy import to avoid loading heavy models at startup
        import sys; sys.path.insert(0, ".")
        from pipeline import EvaluationPipeline
        from config import settings
        settings.SCORING_MODE = scoring_mode

        pipe = EvaluationPipeline()
        pipe.load_answer_key(answer_key_path)
        result = pipe.evaluate_pdf(pdf_path)

        job_store[job_id].update({
            "status": "done",
            "result": result,
            "student_name": result.get("student", {}).get("name", "Unknown"),
            "total_marks":  result.get("total_marks", 0),
            "percentage":   result.get("percentage", 0),
            "grade":        result.get("grade", "F"),
            "finished_at":  datetime.utcnow().isoformat()
        })
        logger.info(f"Job {job_id} completed: {result.get('percentage')}%")
    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        job_store[job_id].update({"status": "error", "error": str(e)})

# ── Endpoints ─────────────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"service": "Kannada Answer Sheet Evaluator", "status": "running", "version": "1.0.0"}

@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

@app.post("/evaluate/single", tags=["Evaluation"], response_model=JobStatus,
          summary="Submit one answer sheet PDF for evaluation")
async def evaluate_single(
    background_tasks: BackgroundTasks,
    answer_sheet: UploadFile = File(..., description="Student answer sheet PDF"),
    answer_key:   UploadFile = File(..., description="Answer key CSV file"),
    scoring_mode: str = Form(default="hybrid",
                             description="keyword | llm_semantic | hybrid | embedding_sim")
):
    """
    Upload one student PDF answer sheet + answer key CSV.
    Returns a job_id to poll for results via GET /jobs/{job_id}.
    """
    job_id = str(uuid.uuid4())
    ts     = datetime.utcnow().isoformat()

    # Save uploaded files
    pdf_path = UPLOAD_DIR / f"{job_id}_sheet.pdf"
    key_path = UPLOAD_DIR / f"{job_id}_key.csv"
    with open(pdf_path, "wb") as f: shutil.copyfileobj(answer_sheet.file, f)
    with open(key_path, "wb") as f: shutil.copyfileobj(answer_key.file, f)

    job_store[job_id] = {"job_id": job_id, "status": "queued", "created_at": ts}
    background_tasks.add_task(run_evaluation, job_id, str(pdf_path),
                              str(key_path), scoring_mode)
    return JobStatus(job_id=job_id, status="queued", created_at=ts)

@app.post("/evaluate/batch", tags=["Evaluation"], response_model=BatchJobResponse,
          summary="Submit multiple answer sheets for batch evaluation")
async def evaluate_batch(
    background_tasks: BackgroundTasks,
    answer_sheets: List[UploadFile] = File(..., description="Multiple student PDFs"),
    answer_key:    UploadFile = File(..., description="Answer key CSV (shared)"),
    scoring_mode:  str = Form(default="hybrid")
):
    """Submit up to 50 student PDFs in one request."""
    if len(answer_sheets) > 50:
        raise HTTPException(status_code=400, detail="Max 50 sheets per batch")

    batch_id = str(uuid.uuid4())
    key_path = UPLOAD_DIR / f"{batch_id}_key.csv"
    with open(key_path, "wb") as f: shutil.copyfileobj(answer_key.file, f)

    job_ids = []
    for sheet in answer_sheets:
        job_id  = str(uuid.uuid4())
        pdf_path = UPLOAD_DIR / f"{job_id}_sheet.pdf"
        with open(pdf_path, "wb") as f: shutil.copyfileobj(sheet.file, f)
        ts = datetime.utcnow().isoformat()
        job_store[job_id] = {"job_id": job_id, "status": "queued", "created_at": ts}
        background_tasks.add_task(run_evaluation, job_id, str(pdf_path),
                                  str(key_path), scoring_mode)
        job_ids.append(job_id)

    return BatchJobResponse(batch_id=batch_id, job_ids=job_ids,
                            total_files=len(job_ids),
                            message="Batch submitted. Poll /jobs/{id} for status.")

@app.get("/jobs/{job_id}", tags=["Jobs"], response_model=JobStatus)
def get_job_status(job_id: str):
    """Poll job status and result."""
    if job_id not in job_store:
        raise HTTPException(status_code=404, detail="Job not found")
    j = job_store[job_id]
    return JobStatus(
        job_id=j["job_id"], status=j["status"], created_at=j["created_at"],
        student_name=j.get("student_name"),
        total_marks=j.get("total_marks"), percentage=j.get("percentage"),
        grade=j.get("grade"), error=j.get("error")
    )

@app.get("/jobs/{job_id}/result", tags=["Jobs"])
def get_job_result(job_id: str):
    """Get full detailed evaluation result."""
    if job_id not in job_store:
        raise HTTPException(status_code=404, detail="Job not found")
    j = job_store[job_id]
    if j["status"] != "done":
        raise HTTPException(status_code=202, detail=f"Job status: {j['status']}")
    return JSONResponse(content=j["result"])

@app.get("/jobs/{job_id}/report", tags=["Jobs"])
def download_report(job_id: str):
    """Download CSV report for a completed job."""
    if job_id not in job_store or job_store[job_id]["status"] != "done":
        raise HTTPException(status_code=404, detail="Result not ready")
    # Generate CSV on-the-fly
    import csv, io
    result = job_store[job_id]["result"]
    buf = io.StringIO()
    fields = ["question_no","max_marks","marks_awarded","percentage",
              "keywords_matched","keywords_missing","llm_feedback"]
    w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for ans in result.get("answers", []):
        ans["keywords_matched"] = "|".join(ans.get("keywords_matched", []))
        ans["keywords_missing"] = "|".join(ans.get("keywords_missing", []))
        w.writerow(ans)
    from fastapi.responses import Response
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=report_{job_id}.csv"})

@app.get("/jobs", tags=["Jobs"])
def list_jobs(status_filter: Optional[str] = None):
    """List all jobs, optionally filtered by status."""
    jobs = list(job_store.values())
    if status_filter:
        jobs = [j for j in jobs if j["status"] == status_filter]
    return {"total": len(jobs), "jobs": [
        {"job_id": j["job_id"], "status": j["status"],
         "student_name": j.get("student_name"),
         "grade": j.get("grade"), "percentage": j.get("percentage")}
        for j in jobs
    ]}

@app.delete("/jobs/{job_id}", tags=["Jobs"])
def delete_job(job_id: str):
    """Remove job from store and clean uploaded files."""
    if job_id not in job_store:
        raise HTTPException(status_code=404, detail="Job not found")
    del job_store[job_id]
    for f in UPLOAD_DIR.glob(f"{job_id}*"):
        f.unlink(missing_ok=True)
    return {"message": "Job deleted"}
