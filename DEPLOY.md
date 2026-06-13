# KAES — Free Deployment Guide

**Frontend**: Vercel (static React build)
**Backend**: Hugging Face Spaces (Docker, persistent `/data`)

Total cost: **$0/month**.

---

## What changed in the repo to make this work

- `Dockerfile` — repo-root Docker image for the backend (Python 3.12 + Tesseract Kannada + OpenCV runtime).
- `.dockerignore` — keeps the image small.
- `README_HF.md` — Hugging Face Space metadata (rename to `README.md` inside the Space repo).
- `backend/config.py` — `DATA_DIR` and `CORS_ORIGINS` now driven by env vars.
- `backend/main.py` — CORS configurable via env, listens on `$PORT`, adds a `/` root route, optional `CORS_ORIGIN_REGEX`.
- `backend/utils/ocr_engine.py` — EasyOCR cache lives under `DATA_DIR` (so it survives Space restarts).
- `frontend/src/api/client.ts` — base URL driven by `VITE_API_BASE`.
- `frontend/src/vite-env.d.ts` — TS types for `import.meta.env`.
- `frontend/.env.example`, `frontend/.env.production.example`, `frontend/vercel.json`.

Local dev workflow is **unchanged** — `VITE_API_BASE` defaults to empty so Vite still proxies `/api` to `localhost:8000`.

### Local API keys (`backend/.env`)

Put `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, etc. in **`backend/.env`** (next to `config.py`). The backend loads that file explicitly, then optionally a `.env` in the shell’s current directory, so **`uvicorn main:app`** works from the repo root or from `backend/`. Check `GET /api/health` → `env` for `groq_configured` / `gemini_configured` / `openai_configured`.

---

## Part 1 — Deploy the backend to Hugging Face Spaces

### 1.1 Create the Space

1. Sign up / log in at <https://huggingface.co>.
2. Go to <https://huggingface.co/new-space>.
3. Fill in:
   - **Owner**: your username
   - **Space name**: e.g. `kaes` (the URL becomes `https://<user>-kaes.hf.space`)
   - **License**: MIT
   - **Select the SDK**: **Docker** → **Blank**
   - **Space hardware**: **CPU basic — Free**
   - **Persistent storage**: **Small (50 GB) — Free**  ← important, this is the `/data` mount
   - **Visibility**: Private (recommended) or Public
4. Click **Create Space**.

### 1.2 Push the code

The Space is a git repo. Two ways:

**Option A — Push the existing repo to a new HF Space remote (recommended):**

```bash
cd /home/darling/Documents/KAES

# Use README_HF.md as the Space's README (HF needs YAML frontmatter at root)
cp README_HF.md README.md   # ⚠️ overwrites the project README; commit a copy first if you care

git remote add hfspace https://huggingface.co/spaces/<your-username>/kaes
git push hfspace main       # or: git push hfspace HEAD:main
```

When prompted for credentials use a **Hugging Face access token** with **write** permission (Settings → Access Tokens).

**Option B — Keep your project README intact:** create the HF Space as a separate folder/repo and copy in just `Dockerfile`, `.dockerignore`, `README_HF.md` (renamed to `README.md`), and `backend/`.

### 1.3 Add Secrets

In the Space → **Settings → Variables and secrets → New secret**, add:

| Key | Value |
|-----|-------|
| `GROQ_API_KEY` | your Groq key |
| `GROQ_API_KEY_2` | second Groq key (optional) |
| `GEMINI_API_KEY` | your Gemini key |
| `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3` | extra Gemini keys (optional) |
| `OPENAI_API_KEY` | optional fallback |
| `OLLAMA_CLOUD_KEY`, `_2`, `_3` | optional |
| `ADMIN_USERNAME` | e.g. `admin` |
| `ADMIN_PASSWORD` | **change from the default!** |
| `CORS_ORIGINS` | `https://<your-vercel-app>.vercel.app` (you'll get this after Part 2 — for now use `https://*.vercel.app` won't work, leave a placeholder and update later) |
| `CORS_ORIGIN_REGEX` | (optional) `https://<your-vercel-app>(-[a-z0-9-]+)?\.vercel\.app` to allow preview URLs |
| `FAST_MODE` | `0` (cloud LLM scoring) |

> **Important**: Variables vs Secrets — `CORS_ORIGINS` and `FAST_MODE` are fine as Variables (visible in logs). API keys and `ADMIN_PASSWORD` must be Secrets.

### 1.4 Wait for the build

The first build takes **6–12 minutes** (apt installs + pip installs). Watch the **Logs** tab.

When the Space shows **Running**, test it from your local machine:

```bash
curl https://<your-username>-kaes.hf.space/api/health
```

You should get JSON listing all providers as `available: true`.

### 1.5 Note the URL

Copy the Space's public URL — you need it for Vercel:

```
https://<your-username>-kaes.hf.space
```

---

## Part 2 — Deploy the frontend to Vercel

### 2.1 Push the repo to GitHub (if not already)

Vercel pulls from GitHub/GitLab/Bitbucket. Skip if your repo is already there.

```bash
gh repo create kaes --public --source=. --remote=origin --push
# or do it manually via https://github.com/new
```

### 2.2 Import on Vercel

1. Go to <https://vercel.com/new> and **Import** your GitHub repo.
2. **Framework preset**: Vite (auto-detected from `frontend/vercel.json`).
3. **Root directory**: click **Edit** → set to `frontend`.
4. **Build command**: `npm run build` (auto)
5. **Output directory**: `dist` (auto)
6. **Environment variables** — click **Add**:
   - **Key**: `VITE_API_BASE`
   - **Value**: `https://<your-username>-kaes.hf.space` (no trailing slash)
   - Apply to: **Production**, **Preview**, **Development** (all three)
7. Click **Deploy**.

> **Node version**: Vercel uses Node 20+ by default — `vite@7` requires Node ≥ 20.19, ✅ compatible.

### 2.3 Wait ~1–2 min for the build

Vercel will give you a URL like `https://kaes-frontend-<hash>.vercel.app` and (after first deploy) a stable production URL like `https://kaes-frontend.vercel.app`.

### 2.4 Update the backend's CORS allow-list

Go back to your HF Space → **Settings → Variables** → edit `CORS_ORIGINS`:

```
https://kaes-frontend.vercel.app
```

(Add multiple comma-separated if you want previews too, or use `CORS_ORIGIN_REGEX` instead.)

The Space will auto-restart (~1 min).

---

## Part 3 — Verify end-to-end

1. Open `https://kaes-frontend.vercel.app/login`.
2. Log in with `ADMIN_USERNAME` / `ADMIN_PASSWORD` you set on HF.
3. **Network tab** in DevTools should show requests going to `https://<your-user>-kaes.hf.space/api/...` and returning 200.
4. Upload an answer key CSV and a sample student PDF — confirm OCR + scoring works.
5. Check `https://<your-user>-kaes.hf.space/api/health` — circuit breakers should stay `CLOSED`.

---

## Operational notes & gotchas

| Issue | What to do |
|-------|------------|
| **Cold starts**: Free Spaces sleep after ~48 h idle | First request takes 30–60 s while it wakes. Fine for evaluation tools used a few times a week. |
| **Single worker**: in-memory job state (`_T`, `_J` in `main.py`) is per-process | Don't scale beyond 1 instance until you move job state to SQLite/Redis. |
| **Long PDF batches**: a 50-PDF batch may take 10+ minutes | HF Spaces has no request timeout, but the browser may give up. The frontend polls `/api/evaluate/{jid}/progress` so it's resilient — but keep the tab open. |
| **DB backups**: SQLite lives at `/data/aes_database.db` on HF | Periodically download via `huggingface-cli upload --repo-type space ... /data/aes_database.db` or just make a copy via the Space's **Files** tab. |
| **Updating code**: `git push hfspace main` triggers a rebuild | Build takes ~6 min. Schedule deploys outside evaluation windows. |
| **Vercel preview deploys**: each PR gets a unique URL | Either use `CORS_ORIGIN_REGEX` on the backend, or rely on Vercel's "Production-only" flag for `VITE_API_BASE`. |
| **Costs creep**: HF "ZeroGPU" / paid hardware is offered in the UI | Stick with **CPU basic — free**. The pipeline runs cloud LLMs anyway, no GPU needed. |
| **Default admin password** | Always set `ADMIN_PASSWORD` as a Secret. The default `Admin@123` is insecure. |

---

## Rollback / running locally still works

Nothing in this setup breaks local dev:

```bash
# Backend
cd backend
../.venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000

# Frontend (in another terminal — VITE_API_BASE unset → uses Vite proxy)
cd frontend
PATH="/usr/share/cursor/resources/app/resources/helpers:$PATH" \
  ./node_modules/.bin/vite --host 0.0.0.0 --port 5173
```

`DATA_DIR` defaults to `backend/`, so your existing `aes_database.db` is untouched.
