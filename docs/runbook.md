# Runbook

## PostgreSQL (recommended)
1. Copy `.env.example` to `.env`; set a strong local `POSTGRES_PASSWORD` and optional `OPENROUTER_API_KEY`.
2. `docker compose up --build -d`
3. In a second terminal: `docker compose exec api python scripts/generate_data.py --claims 2500 --history 250000`
4. `docker compose exec api python scripts/load_data.py`
5. `docker compose exec api python scripts/evaluate.py`
6. `docker compose exec api python scripts/predict_test.py`
7. `docker compose exec api python scripts/validate_submission.py`
8. Open `http://localhost:8000/` and `/docs`.

CI also starts PostgreSQL 16 and runs `scripts/postgres_smoke.py` to verify schema creation, JSONB persistence, grouped meal aggregation, duplicate lookup and the unique duplicate index. The local build environment used for this ZIP did not have Docker/PostgreSQL available, so run this workflow on GitHub Actions before claiming a local PostgreSQL runtime test.\n\n## SQLite fallback
`pip install -r requirements.txt`; `python scripts/generate_data.py`; `python scripts/load_data.py`; `uvicorn app.main:app --reload`.

## Troubleshooting
- Docker unavailable: install/start Docker Desktop or use SQLite fallback.
- PostgreSQL connection failure: wait for `db` health check; verify `.env` password matches Compose.
- Embedding retrieval says `lexical_fallback`: allow network access for the first model download and inspect installed `sentence-transformers` dependencies.
- LLM disabled: set `OPENROUTER_API_KEY` in local `.env`; free route availability and rate limits are controlled by provider.
- OCR unavailable: install Tesseract and ensure executable is on PATH.
- CI: GitHub Actions installs Tesseract, installs pinned dependencies and runs `pytest -q`.
