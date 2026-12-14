# Query plans

`GET /database/query-plans` returns SQLite `EXPLAIN QUERY PLAN` output for employee/date and duplicate lookups. Capture actual output before and after `POST /database/indexes` if comparing index impact. Do not claim an index improved performance unless the plan and measurements support that conclusion. SQLite does not support `EXPLAIN ANALYZE` or declarative table partitioning.
