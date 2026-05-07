---
title: KAES Backend
emoji: 🖊️
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
short_description: Kannada handwritten answer-sheet evaluation API (FastAPI)
---

# KAES — Backend (Hugging Face Space)

This Space runs the **KAES FastAPI backend** in a Docker container.
The React frontend is deployed separately on Vercel and points to this Space's URL.

- **API base**: this Space's public URL (e.g. `https://your-username-kaes.hf.space`)
- **Health**: `GET /api/health`
- **Auto-generated docs**: `GET /docs`
- **Persistent storage**: `/data` — holds `aes_database.db`, EasyOCR caches, HF model caches.

## Required Space Secrets

Set these in **Settings → Variables and secrets → New secret**:

| Key | Required | Purpose |
|-----|----------|---------|
| `GROQ_API_KEY` | recommended | Primary vision + text provider |
| `GROQ_API_KEY_2` | optional | Second key for rotation |
| `GEMINI_API_KEY` | recommended | Fallback vision + text |
| `GEMINI_API_KEY_2` / `_3` | optional | Extra Gemini keys |
| `OPENAI_API_KEY` | optional | Last-resort paid fallback |
| `OLLAMA_CLOUD_KEY` / `_2` / `_3` | optional | Ollama Cloud keys |
| `ADMIN_USERNAME` | optional | Defaults to `admin` |
| `ADMIN_PASSWORD` | **strongly recommended** | Override the default `Admin@123` |
| `CORS_ORIGINS` | **required** | Comma-separated list of allowed frontend origins, e.g. `https://kaes.vercel.app` |
| `CORS_ORIGIN_REGEX` | optional | Regex to allow Vercel preview URLs, e.g. `https://kaes-frontend-.*\.vercel\.app` |
| `FAST_MODE` | optional | `0` (cloud LLM scoring) / `1` (offline only) |

`PORT` and `DATA_DIR` are set inside the Dockerfile — do not override.

## How HF Spaces builds this

1. Reads this `README.md` frontmatter → sees `sdk: docker`, `app_port: 7860`.
2. Builds the `Dockerfile` at the repo root.
3. Mounts `/data` as a persistent volume.
4. Injects each Secret as an environment variable.
5. Starts the container — uvicorn binds to `0.0.0.0:7860`.
