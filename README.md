# ClaimWise — Expense Claim Checker
**ValueHealth AI/ML Hiring Hackathon · Track A**

ClaimWise is an expense-claim review prototype that extracts information from receipts, retrieves relevant reimbursement-policy rules, and evaluates claims using deterministic Python and SQL controls. It includes a web dashboard, synthetic datasets, claim history, audit records, evaluation scripts and optional LLM-assisted explanations.

**Important:** All included employee IDs, vendors, claims and receipts are fictional. This is a hackathon prototype, not a financial, tax or legal compliance product. Receipt extraction is best-effort and extracted values must be checked by a human. The LLM is advisory only; deterministic policy controls determine the final decision.

## 1. Features

- Web dashboard for claim submission, claim history, policy rules and overview statistics.
- Receipt extraction from supported text PDFs and TXT files, with OCR support for scanned PDFs and image receipts when Tesseract is installed.
- Validation of claim identifiers, categories, amounts, dates and relevant claim fields.
- Numbered reimbursement policy with explicit `APPROVE`, `REJECT` and `NEEDS_INFO` outcomes.
- Policy retrieval using sentence-transformer embeddings and cosine similarity, with a lexical fallback if the embedding model cannot be loaded.
- Optional OpenRouter or OpenAI LLM explanations grounded in retrieved policy passages. The LLM cannot authorize payment or override deterministic controls.
- Duplicate-claim checks and same-employee, same-day meal aggregation.
- PostgreSQL support, SQLite fallback, parameterised queries, audit history and database indexes.
- Health and version endpoints, automated tests and evaluation/prediction scripts.

## 2. Quick start

### Option A — PostgreSQL with Docker Compose

Prerequisites: Docker Engine or Docker Desktop with Docker Compose.

1. Create your local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Set a secure local `POSTGRES_PASSWORD` in `.env`. Add an LLM API key only if you want LLM-generated explanations. **Never commit `.env`.**

3. Build and start the services:

   ```powershell
   docker compose up --build -d
   ```

4. Generate the synthetic claims and history:

   ```powershell
   docker compose exec api python scripts/generate_data.py --claims 2500 --history 250000
   ```

5. Load the historical claims:

   ```powershell
   docker compose exec api python scripts/load_data.py
   ```

6. Run development evaluation, generate held-out predictions and validate the output:

   ```powershell
   docker compose exec api python scripts/evaluate.py
   docker compose exec api python scripts/predict_test.py
   docker compose exec api python scripts/validate_submission.py
   ```

7. Capture query-plan evidence on a disposable database:

   ```powershell
   docker compose exec api python scripts/query_plan_report.py --before-after
   ```

8. Open the dashboard and API documentation:

   - Dashboard: http://localhost:8000/
   - API documentation: http://localhost:8000/docs

### Option B — Local SQLite setup (Windows PowerShell)

Prerequisites: Python version compatible with the pinned dependencies.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/generate_data.py --claims 2500 --history 250000
python scripts/load_data.py
python scripts/evaluate.py
python scripts/predict_test.py
python scripts/validate_submission.py
```

Start the application:

```powershell
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/ for the dashboard and http://127.0.0.1:8000/docs for the API explorer.

For macOS/Linux, activate the environment with:

```bash
source .venv/bin/activate
```

## 3. Synthetic data and leakage controls

The dataset is generated locally by `scripts/generate_data.py`. It contains no third-party or real-world personal data.

Default generated dataset:

| Dataset | Rows |
|---|---:|
| Development claims | 1,750 |
| Held-out test claims | 750 |
| Development labels | 1,750 |
| Synthetic historical claims | 250,000 |

- Seed: `20261214`.
- Development inputs: `data/claims_dev.csv`.
- Development labels: `data/dev_labels.csv`.
- Held-out inputs: `data/claims_test.csv`.
- Private held-out labels: `data/private_test_labels.csv` (local only; must not be committed).
- Historical data: `data/claims_history.csv`.

The prediction script must use the held-out input file only. Do not inspect private test labels or use them to tune rules, prompts, thresholds or code. The validation script checks that the generated prediction IDs match the held-out input IDs.

The synthetic scenarios include missing fields, unclear totals, duplicate invoices, cab time boundaries, airport transfers, hotel approval boundaries and same-employee same-day meal claims. These are designed test cases, not estimates of real-world claim frequencies.

See `DATA.md` for generation details, fields, split information, limitations and leakage controls.

## 4. Policy and decision approach

The policy is defined in `policy.md` and the accompanying policy-book PDF. Each decision should include its outcome, explanation and relevant rule reference.

The application uses deterministic Python and SQL checks for the final reimbursement decision. The optional LLM provides an advisory explanation only. It must not override the policy engine's outcome.

The project includes proposed policy extensions R8 and R9. These must not be described as official organiser-announced rules unless the team has verified the exact wording with the organisers.

## 5. AI and semantic retrieval configuration

Copy `.env.example` to `.env` and configure one of the following only if LLM explanations are required:

- `OPENROUTER_API_KEY` and optionally `OPENROUTER_MODEL`.
- `OPENAI_API_KEY` and optionally `OPENAI_MODEL`.

The default embedding model is `sentence-transformers/all-MiniLM-L6-v2`, configurable through `RAG_EMBEDDING_MODEL`. The first use may require an internet connection to download the model.

If embedding retrieval cannot be loaded, the application falls back to lexical retrieval. Check the `retrieval_mode` field in the API response. A run marked `lexical_fallback` must not be reported as an embedding-based semantic retrieval run.

The LLM API key is optional. No secret key should be stored in source code or committed to the repository.

## 6. API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Web dashboard |
| GET | `/health` | Health check |
| GET | `/version` | Application and version information |
| GET | `/policy` | Numbered reimbursement policy |
| GET | `/ai/status` | Embedding and LLM configuration status |
| POST | `/ai/ask` | Ask a policy question |
| POST | `/extract` | Extract fields from a receipt |
| POST | `/claims/decide` | Validate, evaluate and persist a claim |
| GET | `/claims?limit=100` | Retrieve recent claims and decisions |
| GET | `/dashboard/stats` | Dashboard statistics |
| GET | `/database/query-plans` | Query-plan information |
| POST | `/database/indexes` | Create history indexes |

Interactive API documentation is available at `/docs` while the application is running.

## 7. Tests and evaluation

Run the automated tests:

```powershell
python -m pytest -q
```

Run the development evaluation and held-out prediction pipeline:

```powershell
python scripts/evaluate.py
python scripts/predict_test.py
python scripts/validate_submission.py
```

The development evaluation compares the deterministic system's decisions with synthetic development labels and writes the evaluation report under `reports/`. The labels are generated from a synthetic rule oracle. Therefore, development accuracy measures consistency with that generator; it is not independent evidence of real-world performance.

Held-out predictions are generated from `data/claims_test.csv`. Do not report held-out accuracy unless the organisers provide an authorised evaluation result. The prediction file committed for submission must match the organiser's required template and contain one decision and rule reference for every held-out claim.

## 8. Database design and query-plan evidence

The application supports PostgreSQL and a local SQLite fallback. The data model separates claims, decisions, audit records and historical claims. Indexes support employee/date lookups and duplicate-claim checks. Parameterised queries are used for database operations.

The repository includes query-plan reporting. Run the before/after report against a disposable database and retain the actual generated output as evidence. Query plans can vary with database engine, table size, statistics and data distribution.

PostgreSQL runtime validation must be confirmed by a successful PostgreSQL test run. SQLite test results alone do not establish PostgreSQL integration success.

Monthly PostgreSQL range partitioning is a design consideration for a much larger history table; it is not claimed as implemented unless the repository contains and successfully tests the corresponding migration.

## 9. Documentation

- `policy.md` — numbered reimbursement policy.
- `docs/claimwise_policy_book.pdf` — policy-book PDF.
- `docs/data_model.md` — data model, schema and database design.
- `docs/API_REFERENCE.md` — API endpoint reference.
- `docs/runbook.md` — setup and troubleshooting.
- `docs/evaluation.md` — evaluation methodology and error analysis, if present in the final repository.
- `DATA.md` — data generation, fields, split, limitations and leakage controls.
- `AI_USAGE.md` — AI tools used, issues found and human review/ownership disclosure.

The team should confirm that every linked document exists in the repository before submission. Do not leave broken documentation links.

## 10. Team ownership

The README and `AI_USAGE.md` must identify which team member built and reviewed each part. Each team member must make meaningful commits using their own GitHub account and be able to explain the work they contributed.

The current team has two members. The supplied hackathon brief specifies a three-member team, so acceptance of the two-member team must be confirmed with the organisers.

## 11. Known limitations

- All data and labels are synthetic and generated from a rule oracle.
- OCR and receipt extraction can misread dates, amounts or vendor details; human verification is required.
- Embedding retrieval requires the model to be available locally; otherwise the application uses lexical fallback.
- LLM explanations require a separately configured API key and are not required for deterministic decisions.
- SQLite is intended as a lightweight local fallback, not a production multi-node database.
- PostgreSQL runtime and load-test claims should be made only after successful execution against PostgreSQL.
- Production concurrency, large-scale load and real-world reimbursement accuracy have not been established.
- Proposed policy extensions and policy interpretations must be reconciled with the organisers' final instructions.