# Data model and database design

## Store choice
PostgreSQL 16 is the primary deployment database (Docker Compose). SQLite remains available as a zero-service local fallback. The schema has `claims`, `decisions`, `audit_log`, and `claims_history`.

## Constraints
Claims use a primary key on `claim_id`, required employee/date/category/payload fields, a category CHECK constraint and positive amount CHECK. Decisions reference claims and constrain the decision enum. Historical records have a primary key and positive amount/category checks. The raw claim payload and audit details are JSONB in PostgreSQL.

## Index rationale
- `(employee_id, expense_date)` supports employee/date history queries.
- `(lower(vendor), bill_number, expense_date, amount)` supports normalized duplicate lookup; Both backends use a unique expression index on the synthetic history ledger.
- `(claim_id, created_at)` supports latest decision/audit access.

## Cross-claim aggregation
The daily meal total uses SQL `SUM(amount)` with `GROUP BY employee_id, expense_date`; application code does not loop over prior claims to calculate the total.

## Query-plan evidence
Run `python scripts/query_plan_report.py` against the configured database after loading history. It saves `reports/query_plans.json` with EXPLAIN plans. For an honest before/after comparison, `scripts/query_plan_report.py --before-after` drops only the two history indexes, captures plans, recreates them and captures plans again. Run against a disposable local DB; never drop production indexes. PostgreSQL's planner may prefer a sequential scan for tiny tables; use the full 250,000-row history and inspect actual rows/costs. `EXPLAIN ANALYZE` executes the SELECT.

## Scale-out design (stretch)
For tens of millions of rows, range partition `claims_history` by month on `expense_date` if retention and date-range queries dominate; alternatively hash partition by employee for employee-centric access. Date-range queries benefit from monthly pruning; employee-only queries can span partitions. Partitioning is a design note, not implemented in this one-day prototype.

The checked-in `reports/query_plans.json` is the locally executed SQLite fallback plan. The CI workflow separately provisions PostgreSQL 16, loads the full 250,000-row history and captures PostgreSQL `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` plans in its job output. Run the same script with `DATABASE_URL` set to your Compose PostgreSQL URL to generate a PostgreSQL-specific JSON report locally.
