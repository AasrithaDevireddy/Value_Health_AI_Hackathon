# Query plans

`GET /database/query-plans` returns `EXPLAIN` output for employee/date and duplicate lookups in the active backend.

Use the script for before-and-after index evidence:

```powershell
python scripts/query_plans.py --db-type sqlite --sqlite-path runtime/expense_checker.db
python scripts/query_plans.py --db-type postgresql --database-url $env:DATABASE_URL
```

Do not claim an index improved performance unless the plans and measurements support that conclusion. PostgreSQL supports `EXPLAIN (ANALYZE, BUFFERS)`, while SQLite reports `EXPLAIN QUERY PLAN`.
