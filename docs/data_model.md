# Data model

- `claims`: validated claim payload and extracted fields; `claim_id` primary key; category and amount constraints.
- `decisions`: append-only decision history, rule ID, reason and confidence indicator; foreign key to claims.
- `audit_log`: event details for traceability.
- `claims_history`: synthetic historical data for duplicate and employee/date queries.

SQLite and PostgreSQL use separate schemas. SQLite stores JSON payloads as text; PostgreSQL stores `payload_json` and `raw_extracted_data` as JSONB. PostgreSQL 16 is the Docker default.

Employee/date and composite duplicate indexes match actual lookup patterns. A unique composite index in `claims_history` prevents a duplicate bill key in that historical table. PostgreSQL advisory locks protect validation of concurrent claims. Monthly date-range partitioning is provided as an optional PostgreSQL script and is not enabled by default.
