# ClaimWise — Expense Claim Checker (Track A)

A local, runnable expense-review prototype with a web dashboard, receipt extraction, deterministic reimbursement-policy decisions, audit history, SQLite persistence, synthetic datasets and automated tests.

> **Important:** all generated records and vendor names are fictional. This is a hackathon prototype, not a financial or tax compliance product. Review extracted fields before submission. The decision engine is deterministic and explainable; policy retrieval is lexical retrieval, not an embedding-based LLM/RAG system. Do not describe it as an LLM unless you add and evaluate an actual model integration.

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

## Main features

- Responsive dashboard with overview, claim submission, claim history and policy pages.
- Receipt extraction from text PDFs and TXT; OCR for scanned PDFs and PNG/JPG/WEBP images using Tesseract. Includes a mixed-format synthetic receipt sample pack. Extracted values populate the review form; all values must be verified by a human.
- Pydantic validation: required identifiers, category enum, positive bounded amount, date parsing, bounded text, hotel nights and 24-hour time validation.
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

- Lexical retrieval only; no vector embeddings or generative answer model.
- Regex extraction is best-effort; scanned PDFs need OCR separately, and OCR may misread amounts/dates.
- SQLite is local single-node storage; PostgreSQL migrations, partitioning and production concurrency controls are not included.
- Daily meal aggregation includes previously persisted claims, but the exact policy interpretation for pending claims must be confirmed.
- A cab claim with no time and no airport flag is sent to `NEEDS_INFO`; the rule text should be reconciled with the final official policy.
- Rule confidence is a hand-set indicator, not calibrated probability.
- The generated synthetic labels use a rule oracle. Real unseen claims can behave differently.
