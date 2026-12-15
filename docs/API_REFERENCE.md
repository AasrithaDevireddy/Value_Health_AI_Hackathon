# ClaimWise API reference

Base URL: `http://localhost:8000`. Interactive OpenAPI: `/docs`; schema: `/openapi.json`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness status |
| GET | `/version` | App, model and commit version |
| GET | `/policy` | Numbered R1–R9 policy |
| GET | `/ai/status` | Embedding retrieval mode and LLM configuration |
| POST | `/ai/ask` | Grounded policy question |
| POST | `/extract` | Multipart receipt upload |
| POST | `/claims/decide` | Validate, decide and persist a claim |
| GET | `/claims?limit=100` | Latest claims and decisions |
| GET | `/claims/next-id` | Next sequential claim identifier |
| GET | `/dashboard/stats` | Claim and history counts |
| GET | `/database/query-plans` | Database query plans |
| POST | `/database/indexes` | Create supporting indexes |

## Request examples

### POST `/ai/ask`
`Content-Type: application/json`
```json
{"question":"What is the meal reimbursement limit?"}
```
Returns an answer, retrieved passages, retrieval mode and whether an LLM was enabled. Semantic embeddings require the first-time model download. If unavailable, response passages identify `lexical_fallback`.

### POST `/claims/decide`
```json
{
  "claim_id":"CLM-DEMO-001",
  "employee_id":"EMP-001",
  "employee_grade":"G1",
  "expense_date":"2026-12-01",
  "category":"MEAL",
  "vendor":"Northstar Cafe",
  "bill_number":"INV-DEMO-001",
  "amount":650,
  "trip_purpose":"Client meeting",
  "trip_type":"DOMESTIC"
}
```
Valid categories: `MEAL`, `CAB`, `HOTEL`, `TRAIN`. Decision is `APPROVE`, `REJECT`, or `NEEDS_INFO`. The response includes `rule_id`, reason, confidence, extracted fields, daily meal total, duplicate flag, retrieved policy passages and optional advisory LLM result. The deterministic policy engine is authoritative.

## Error handling
- `422`: invalid request, missing/invalid fields or unsupported input.
- `502`: policy-assistant provider failure.
- `500`: persistence failure.
- `GET /health` confirms process liveness, not database readiness or provider availability.

## Security
Use synthetic data only. Store API keys and database passwords in local environment variables / `.env`; never commit `.env`. Do not send real employee or receipt data to hosted LLMs.
