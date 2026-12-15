# ClaimWise — Expense Claim Checker (Track A)

A local expense-review prototype with a web dashboard, receipt OCR, semantic retrieval-augmented generation (RAG) over numbered reimbursement policies, optional OpenAI LLM assessment, deterministic financial controls, audit history, SQLite persistence, synthetic datasets and automated tests.

## Database selection

ClaimWise supports one active database per application instance:

- `DB_TYPE=sqlite` (default for local runs) with `SQLITE_PATH=runtime/expense_checker.db`
- `DB_TYPE=postgresql` with `DATABASE_URL=postgresql://user:password@host:5432/database`

PostgreSQL 16 is the default for Docker Compose. SQLite remains fully supported and is not rewritten or removed. The application never writes to both databases in parallel.

```powershell
# SQLite
$env:DB_TYPE="sqlite"
$env:SQLITE_PATH="runtime/expense_checker.db"
python scripts/load_data.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# PostgreSQL
$env:DB_TYPE="postgresql"
$env:DATABASE_URL="postgresql://claimwise:claimwise@127.0.0.1:5432/claimwise"
python scripts/load_data.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
docker compose up --build -d
docker compose logs -f api
```

### SQLite to PostgreSQL migration

```powershell
$env:DATABASE_URL="postgresql://claimwise:claimwise@127.0.0.1:5432/claimwise"
python scripts/migrate_sqlite_to_postgresql.py --sqlite-path runtime/expense_checker.db --database-url $env:DATABASE_URL
python scripts/load_data.py --db-type postgresql --database-url $env:DATABASE_URL
```

Use `--truncate` to clear target application tables before migration. The script migrates claims, decisions, audit logs and historical claims, including IDs and timestamps, and resets PostgreSQL sequences.

> **Important:** all generated records and vendor names are fictional. This is a hackathon prototype, not a financial or tax compliance product. Review extracted fields before submission. Policy passages are retrieved using sentence-transformer embeddings. When `OPENAI_API_KEY` is configured, an LLM produces a grounded advisory explanation. The LLM is not allowed to authorize payment: deterministic Python/SQL controls remain the final decision authority. Without an API key, semantic RAG still works and LLM assessment is explicitly shown as not configured.

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/generate_data.py --claims 2500 --history 250000
python scripts/load_data.py
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/** for the dashboard and **http://127.0.0.1:8000/docs** for API documentation. The root route serves the frontend; `/docs` is the API explorer, not the dashboard.

macOS/Linux activation: `source .venv/bin/activate`.

## Dataset

`python scripts/generate_data.py` creates 2,500 synthetic claims (1,750 dev, 750 held-out test), mixed-format sample receipts (PDF, PNG and TXT) and 250,000 historical claims. Seed: `20261214`. Change sizes with `--claims` and `--history`. Dev labels are in `data/dev_labels.csv`. Test labels are generated locally as `data/private_test_labels.csv` and are excluded from Git. Never tune on private test labels. Test inputs are `data/claims_test.csv`.

The generator includes missing vendor/invoice/amount, unclear totals, missing business purpose, duplicate invoices, cab time boundaries, airport transfers, hotel approval boundaries and category variation. These are synthetic rule scenarios, not representative real-world frequency estimates.

## AI / RAG setup

1. Install the Python dependencies: `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY` for the free OpenRouter model router (recommended), or `OPENAI_API_KEY` for paid OpenAI. Never commit `.env`.
3. Optionally set `OPENROUTER_MODEL` (default `openrouter/free`) or `OPENAI_MODEL` (default `gpt-4.1-mini`) and `RAG_EMBEDDING_MODEL` (default `sentence-transformers/all-MiniLM-L6-v2`).
4. Start the app. The first semantic retrieval downloads the embedding model if it is not already cached; internet access is required for that first download.
5. Visit the Policy Rules page and use **Ask the policy assistant**, or submit a claim to see retrieved passages and the optional LLM advisory.

Endpoints: `GET /ai/status`, `POST /ai/ask` with `{"question":"..."}`. `POST /claims/decide` returns semantic policy passages and an `ai_assessment` object. If the embedding model cannot load, the application explicitly falls back to lexical retrieval; check `retrieval_mode` in the response. Do not claim semantic retrieval was active for a run if the mode says `lexical_fallback`.

## Main features

- Responsive dashboard with overview, claim submission, claim history and policy pages.
- Receipt extraction from text PDFs and TXT; OCR for scanned PDFs and PNG/JPG/WEBP images using Tesseract. Includes a mixed-format synthetic receipt sample pack. Extracted values populate the review form; all values must be verified by a human.
- Pydantic validation: required identifiers, category enum, positive bounded amount, date parsing, bounded text, hotel nights and 24-hour time validation.
- Semantic policy RAG using `sentence-transformers/all-MiniLM-L6-v2` embeddings and cosine similarity over numbered policy passages.
- Optional OpenAI LLM assessment (`gpt-4.1-mini` by default) that explains the retrieved policy, returns structured advisory output and cites retrieved rule IDs.
- LLM is advisory; deterministic Python/SQL controls decide the final reimbursement outcome, including duplicate and daily-cap enforcement.
- Explicit `APPROVE`, `REJECT`, `NEEDS_INFO` decisions with rule citation, reason and rule-engine confidence indicator.
- Duplicate lookup across historical and submitted claims.
- SQL aggregation for same-employee same-day meal totals.
- SQLite schema constraints, parameterised queries, audit log, employee/date and duplicate indexes.
- Health, version, policy, claims, stats and query-plan endpoints.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Web dashboard |
| GET | `/health` | Liveness |
| GET | `/version` | App/model/commit version |
| GET | `/policy` | Numbered policy |
| GET | `/ai/status` | Embedding/LLM configuration status |
| POST | `/ai/ask` | Semantic RAG policy question answering |
| POST | `/extract` | Extract fields from uploaded receipt |
| POST | `/claims/decide` | Validate, decide and persist a claim |
| GET | `/claims?limit=100` | Recent claims and latest decisions |
| GET | `/dashboard/stats` | Dashboard counts |
| GET | `/database/query-plans` | SQLite query plan evidence |
| POST | `/database/indexes` | Create history indexes |

Example request:

```json
{
  "claim_id":"CLM-DEMO-001",
  "employee_id":"EMP-001",
  "expense_date":"2026-12-01",
  "category":"MEAL",
  "vendor":"Northstar Cafe",
  "bill_number":"INV-DEMO-001",
  "amount":650,
  "trip_purpose":"Client meeting"
}
```

## Run tests and evaluation

```powershell
pytest -q
python scripts/evaluate.py
python scripts/predict_test.py
```

The evaluation compares deterministic decisions with the synthetic development labels and writes `reports/dev_evaluation.json`. Since labels are generated from an explicit synthetic rule oracle, accuracy is only a pipeline consistency check, not independent evidence of real-world performance. The held-out prediction script reads only test inputs, not private test labels.

## Database and query plans

SQLite is used for a zero-configuration local prototype. `claims`, `decisions`, `audit_log` and `claims_history` are separate tables. Indexes support employee/date history lookup and duplicate lookup. Query plans can be inspected through `/database/query-plans`. Run `EXPLAIN QUERY PLAN` before and after index creation if you need comparative evidence; report the actual output from your machine. SQLite does not implement PostgreSQL declarative partitioning. For the 50-million-row design discussion, monthly range partitioning by expense_date is a reasonable PostgreSQL proposal, but it is not implemented here.

## Two-member ownership proposal

- Member 1: policy engine, policy retrieval, edge-case rules, evaluation and tests for decisions.
- Member 2: receipt extraction, validation/API, database schema/queries, frontend and API tests.
- Both: data generation review, integration, query-plan interpretation, documentation and final verification.

Each person must make their own meaningful commits and be able to explain/debug the entire request-to-decision flow.

## Before hackathon submission

1. Confirm the organiser's acceptance of a two-member team; the supplied brief states three members.
2. Merge into the required starter repository if the organiser requires it.
3. At kickoff, incorporate the new 2–3 policy rules and data-layer change. This starter cannot anticipate rules not yet announced.
4. Verify the final policy text with the organisers' announced requirements; this demo policy is self-authored.
5. Run all tests and scripts from a clean clone; inspect the generated query plans.
6. Update `AI_USAGE.md` with actual tools used and three concrete mistakes caught during your work. Do not claim experiences that did not happen.
7. Commit the correct predictions file in the organiser's required format before the code freeze. Keep private labels out of the public repository.

## Known limitations

- If the embedding model cannot be downloaded/loaded, retrieval falls back to lexical matching and reports `lexical_fallback`. Configure an OpenRouter API key (free model router) or OpenAI API key to enable generative answers; no API key is bundled.
- Regex extraction is best-effort; scanned PDFs need OCR separately, and OCR may misread amounts/dates.
- SQLite is local single-node storage; PostgreSQL migrations, partitioning and production concurrency controls are not included.
- Daily meal aggregation includes previously persisted claims, but the exact policy interpretation for pending claims must be confirmed.
- A cab claim with no time and no airport flag is sent to `NEEDS_INFO`; the rule text should be reconciled with the final official policy.
- Rule confidence is a hand-set indicator, not calibrated probability.
- The generated synthetic labels use a rule oracle. Real unseen claims can behave differently.
