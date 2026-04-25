.PHONY: env setup check install install-ml install-dev \
        run-dev run-prod test \
        docker-up docker-down docker-logs docker-ps \
        worker flower clean

# ── First-time setup ─────────────────────────────────────────
env:
	@if [ ! -f .env ]; then \
	  cp .env.example .env; \
	  echo "✅  .env created from .env.example"; \
	  echo "👉  Edit .env and add your GEMINI_API_KEY before continuing."; \
	else \
	  echo "ℹ️   .env already exists. Skipping."; \
	fi

setup: env install
	@echo "✅  Setup complete. Run 'make run-dev' to start."

# ── Local dev ────────────────────────────────────────────────
install:
	pip install -r requirements.txt

install-ml:
	pip install -r requirements-ml.txt

install-dev:
	pip install -r requirements-dev.txt

run-dev:
	uvicorn main:app --reload --host 0.0.0.0 --port 8000

run-prod:
	uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4

worker:
	celery -A app.workers.celery_worker worker --concurrency=4 --loglevel=info

flower:
	celery -A app.workers.celery_worker flower --port=5555

test:
	pytest tests/ -v --tb=short

# ── Docker ───────────────────────────────────────────────────
# NOTE: --env-file .env  substitutes ${VAR} inside the compose file
#        env_file: .env  inside compose passes vars INTO each container
#       Both are needed and work together.

docker-up: env
	docker compose -f deploy/docker-compose.yml --env-file .env up --build -d

docker-down:
	docker compose -f deploy/docker-compose.yml down

docker-logs:
	docker compose -f deploy/docker-compose.yml logs -f

docker-ps:
	docker compose -f deploy/docker-compose.yml ps

# ── Cleanup ──────────────────────────────────────────────────
clean:
	find . -type f -name '*.pyc' -delete
	find . -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null; true
