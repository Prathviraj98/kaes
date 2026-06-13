"""
KAES Backend Configuration
===========================
All providers: Groq (3 keys), Gemini (3 keys), OllamaCloud (3 keys), OpenAI (1 key).
Local LLMs are DISABLED — cloud-only pipeline.

Secrets: use backend/.env (loaded automatically next to this file) — see DEPLOY.md.

Key-rotation priority (best → last resort):
  Vision  : Groq llama-4-scout → OllamaCloud → Gemini → OpenAI
  Text    : Groq llama-3.3-70b → Gemini → OpenAI
  Scoring : Offline TF-IDF+BM25+Keyword (fast) → Cloud LLM (FAST_MODE=0)
"""
import os, warnings
from pathlib import Path
from dotenv import load_dotenv

# Always load the .env next to this file first (works when cwd is repo root).
BASE_DIR = Path(__file__).parent.resolve()
_env_backend = BASE_DIR / ".env"
if _env_backend.is_file():
    load_dotenv(_env_backend)
# CWD .env fills any vars not already set (e.g. monorepo root .env)
load_dotenv()

# ── Legacy / mistaken variable names (do not document as primary) ───────────
if not (os.getenv("GROQ_API_KEY") or "").strip():
    _g = (os.getenv("GCP_API_KEY") or "").strip()
    if _g.startswith("gsk_"):
        os.environ["GROQ_API_KEY"] = _g

if not (os.getenv("GEMINI_API_KEY") or "").strip():
    for _alt in ("GOOGLE_API_KEY", "GENAI_API_KEY", "GOOGLE_GENAI_API_KEY"):
        _v = (os.getenv(_alt) or "").strip()
        if _v and _v not in ("your_key_here", "your_gemini_api_key_here"):
            os.environ["GEMINI_API_KEY"] = _v
            break

if _env_backend.is_file():
    print(f"[config] Environment file: {_env_backend}")

# DATA_DIR is the writable, persistent directory for the SQLite DB, uploads,
# and OCR caches. On Hugging Face Spaces set DATA_DIR=/data (persistent volume).
# Locally it defaults to the backend folder so existing dev workflow keeps working.
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR))).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH  = str(DATA_DIR / "aes_database.db")

# Comma-separated list of allowed CORS origins for the React frontend.
# Default keeps local dev working; in production set e.g.
# CORS_ORIGINS=https://kaes.vercel.app,https://kaes-staging.vercel.app
CORS_ORIGINS = [
    o.strip() for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if o.strip()
]

# ── Groq — 3 keys, rotated via GroqKeyManager ────────────────────────────────
# Best free tier: vision=llama-4-scout, text=llama-3.3-70b
# ~14,400 req/day per key  →  ~43,200 req/day total
GROQ_API_KEY   = os.getenv("GROQ_API_KEY",   "")
GROQ_API_KEY_2 = os.getenv("GROQ_API_KEY_2", "")
GROQ_API_KEY_3 = ""  # removed — returned 401
GROQ_KEYS      = [k.strip() for k in [GROQ_API_KEY, GROQ_API_KEY_2, GROQ_API_KEY_3]
                  if k and k.strip() and k.strip() not in ("", "your_key_here")]

GROQ_BASE_URL  = "https://api.groq.com/openai/v1"
GROQ_VISION    = "meta-llama/llama-4-scout-17b-16e-instruct"   # multimodal, Kannada-capable
GROQ_TEXT      = "llama-3.3-70b-versatile"                     # best free text model
GROQ_TEXT_FAST = "llama-3.1-8b-instant"                        # ultra-fast fallback

# ── Gemini — 3 keys, rotated via GeminiKeyManager ────────────────────────────
# gemini-2.0-flash: FREE 1,500 req/day/key  →  4,500 req/day total
# gemini-2.5-flash: paid but more capable
GEMINI_API_KEY   = os.getenv("GEMINI_API_KEY",   "")
GEMINI_API_KEY_2 = os.getenv("GEMINI_API_KEY_2", "")
GEMINI_API_KEY_3 = os.getenv("GEMINI_API_KEY_3", "")
GEMINI_KEYS      = [k.strip() for k in [GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3]
                    if k and k.strip() and k.strip() not in ("", "your_key_here")]

# FIX: Reserve Gemini keys EXCLUSIVELY for evaluation — shared quota causes mid-batch 429.
# Model priority: 2.0-flash (free, high RPD) first, then 2.5-flash (better quality)
GEMINI_MODELS       = ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
GEMINI_VISION_MODEL = "gemini-2.0-flash"

# ── OpenAI — 1 key, last-resort only (paid) ──────────────────────────────────
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODELS  = ["gpt-4o-mini", "gpt-4o"]   # mini first to save cost

# ── Ollama Cloud — 3 keys, rotated (existing logic) ──────────────────────────
OLLAMA_CLOUD_KEY   = os.getenv("OLLAMA_CLOUD_KEY",   "")
OLLAMA_CLOUD_KEY_2 = os.getenv("OLLAMA_CLOUD_KEY_2", "")
OLLAMA_CLOUD_KEY_3 = os.getenv("OLLAMA_CLOUD_KEY_3", "")
OLLAMA_CLOUD_KEYS  = [k.strip() for k in
                      [OLLAMA_CLOUD_KEY, OLLAMA_CLOUD_KEY_2, OLLAMA_CLOUD_KEY_3]
                      if k and k.strip() and k.strip() not in
                      ("", "your_key_here", "your_first_key_here", "your_second_key_here")]

OLLAMA_CLOUD_BASE_URL      = "https://ollama.com/v1"
# FIX: Previous models all returned 404 (not deployed). Set correct names in .env:
#   OLLAMA_CLOUD_VISION_MODELS=model1,model2  and  OLLAMA_CLOUD_VISION_ENABLED=true
_raw_vision_env = os.getenv("OLLAMA_CLOUD_VISION_MODELS", "").strip()
OLLAMA_CLOUD_VISION_MODELS  = [m.strip() for m in _raw_vision_env.split(",") if m.strip()]
OLLAMA_CLOUD_VISION_ENABLED = (
    os.getenv("OLLAMA_CLOUD_VISION_ENABLED", "false").lower() == "true"
    and bool(OLLAMA_CLOUD_VISION_MODELS)
)
OLLAMA_CLOUD_TEXT_MODELS   = ["qwen3-30b-a3b", "llama3.3", "gemma3"]

# ── OpenRouter (optional — disabled if no key) ────────────────────────────────
OPENROUTER_API_KEY    = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL   = "https://openrouter.ai/api/v1"
OPENROUTER_VISION_MODELS = ["qwen/qwen-2.5-vl-72b-instruct"]
OPENROUTER_TEXT_MODELS   = ["qwen/qwen-2.5-72b-instruct"]

# ── Local Ollama — DISABLED (user uninstalled) ────────────────────────────────
LOCAL_OLLAMA_BASE_URL = os.getenv("LOCAL_OLLAMA_BASE_URL", "http://localhost:11434")
LOCAL_VISION_MODEL    = os.getenv("LOCAL_VISION_MODEL",    "qwen2.5vl:3b")
LOCAL_TEXT_MODEL      = os.getenv("LOCAL_TEXT_MODEL",      "qwen2.5:3b")

# ── Runtime flags ─────────────────────────────────────────────────────────────
API_TIMEOUT   = int(os.getenv("API_TIMEOUT",   "30"))
CLOUD_TIMEOUT = int(os.getenv("CLOUD_TIMEOUT", "45"))  # FIX: 30→45s handles dense pages
# FAST_MODE=0 → cloud LLM scoring ON; FAST_MODE=1 → offline TF-IDF only
FAST_MODE     = int(os.getenv("FAST_MODE", "0")) == 1
# Sentence-transformers (Kannada + multilingual SBERT) — strongly recommended for
# fair semantic marks. Default off for small deploys; set ENABLE_LOCAL_MODELS=true locally.
ENABLE_LOCAL_MODELS = os.getenv("ENABLE_LOCAL_MODELS", "false").strip().lower() in (
    "1", "true", "yes", "on",
)
MAX_BATCH_SIZE = int(os.getenv("MAX_BATCH_SIZE", "500"))
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@123")

# ── Scoring weights ───────────────────────────────────────────────────────────
SBERT_WEIGHT   = 0.40
TFIDF_WEIGHT   = 0.35
KEYWORD_WEIGHT = 0.25
BM25_WEIGHT    = 0.05   # bonus only (never negative)
LLM_WEIGHT     = 0.50   # blend when cloud scoring is used

# ── Grade scale ───────────────────────────────────────────────────────────────
GRADE_SCALE = [
    (90, 100, "O",  "Outstanding"),
    (80,  89, "A+", "Excellent"),
    (70,  79, "A",  "Very Good"),
    (60,  69, "B+", "Good"),
    (50,  59, "B",  "Average"),
    (40,  49, "C",  "Below Average"),
    (0,   39, "F",  "Fail"),
]

# ── Startup validation ────────────────────────────────────────────────────────
if not GROQ_KEYS:
    warnings.warn("[config] No GROQ_API_KEY set — Groq vision/text unavailable.", stacklevel=2)
else:
    print(f"[config] Groq: {len(GROQ_KEYS)} key(s) loaded. Primary model: {GROQ_VISION}")

if not GEMINI_KEYS:
    warnings.warn("[config] No GEMINI_API_KEY set — Gemini unavailable.", stacklevel=2)
else:
    print(f"[config] Gemini: {len(GEMINI_KEYS)} key(s) loaded. Primary model: {GEMINI_VISION_MODEL}")

if not OLLAMA_CLOUD_KEYS:
    warnings.warn("[config] No OLLAMA_CLOUD_KEY set — OllamaCloud unavailable.", stacklevel=2)
else:
    _vis = ("vision DISABLED (set OLLAMA_CLOUD_VISION_ENABLED=true + OLLAMA_CLOUD_VISION_MODELS in .env)"
            if not OLLAMA_CLOUD_VISION_ENABLED
            else f"{len(OLLAMA_CLOUD_VISION_MODELS)} vision model(s) active")
    print(f"[config] OllamaCloud: {len(OLLAMA_CLOUD_KEYS)} key(s) loaded. {_vis}")

print(f"[config] FAST_MODE={'ON (offline only)' if FAST_MODE else 'OFF (cloud LLM enabled)'}")
print(f"[config] Local SBERT models: {'ENABLED' if ENABLE_LOCAL_MODELS else 'DISABLED (set ENABLE_LOCAL_MODELS=true for better Kannada scoring)'}")
