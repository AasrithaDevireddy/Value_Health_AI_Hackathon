# Data model

- `claims`: validated claim payload and extracted fields; `claim_id` primary key; category and amount constraints.
- `decisions`: append-only decision history, rule ID, reason and confidence indicator; foreign key to claims.
- `audit_log`: event details for traceability.
- `claims_history`: synthetic historical data for duplicate and employee/date queries.

SQLite was selected for local reproducibility without Docker. Employee/date and composite duplicate indexes match actual lookup patterns. Monthly date-range partitioning is a future PostgreSQL design, not an implemented feature.
