# =============================================================================
# KAES Backend — Hugging Face Spaces compatible image
# =============================================================================
#  Build context: repo root
#  Listens on   : $PORT (HF Spaces injects PORT=7860)
#  Persistent FS: /data  (HF Spaces persistent storage; DATA_DIR points here)
#  Secrets      : injected via HF Space "Secrets" → standard env vars
# =============================================================================
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/data/.cache/huggingface \
    XDG_CACHE_HOME=/data/.cache \
    DATA_DIR=/data \
    PORT=7860

# ── System deps ──────────────────────────────────────────────────────────────
# tesseract-ocr-kan       : Kannada OCR data
# tesseract-ocr-eng       : English OCR data (cover-page metadata)
# poppler-utils           : pdf2image fallback
# libgl1 / libglib2.0-0   : OpenCV runtime libs (cv2)
# fonts-noto-* / locales  : correct rendering of Kannada strings in logs/PDFs
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-kan \
        tesseract-ocr-eng \
        poppler-utils \
        libgl1 \
        libglib2.0-0 \
        libsm6 libxext6 libxrender1 \
        fonts-noto fonts-noto-core \
        ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ── Python deps (cached layer) ───────────────────────────────────────────────
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip \
 && pip install -r /app/backend/requirements.txt

# ── App source ───────────────────────────────────────────────────────────────
COPY backend /app/backend

# HF Spaces requires the container to run as a non-root user (uid 1000).
# /data is the only path guaranteed to be writable + persistent.
RUN useradd -m -u 1000 appuser \
 && mkdir -p /data \
 && chown -R appuser:appuser /app /data
USER appuser

WORKDIR /app/backend

EXPOSE 7860

# Single worker is intentional: in-memory job state (_T, _J in main.py) is
# not shared across processes. Scale horizontally only after moving job state
# to Redis or the SQLite DB.
CMD ["sh", "-c", "python -m uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}"]
