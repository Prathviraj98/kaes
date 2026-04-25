"""
config.py — Central configuration for the Kannada Evaluation System
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # App
    APP_NAME: str = "Kannada Answer Sheet Evaluator"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # LLM / AI
    GEMINI_API_KEY: str = ""          # Google Gemini (best for Indic scripts)
    OPENAI_API_KEY: str = ""          # OpenAI fallback
    OCR_ENGINE: str = "google_vision" # google_vision | tesseract | gemini_vision

    # Google Cloud
    GOOGLE_APPLICATION_CREDENTIALS: str = ""
    GCS_BUCKET_NAME: str = "kannada-eval-bucket"

    # Database
    DATABASE_URL: str = "postgresql://user:pass@localhost:5432/kannada_eval"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Scoring
    SCORING_MODE: str = "llm_semantic"  # keyword | llm_semantic | hybrid
    SIMILARITY_THRESHOLD: float = 0.75
    PARTIAL_CREDIT: bool = True

    # Paths
    BASE_DIR: Path = Path(__file__).parent
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    RESULTS_DIR: Path = BASE_DIR / "results"

    class Config:
        env_file = ".env"

settings = Settings()
