-- Optional PostgreSQL 16 monthly partitioning stretch feature.
-- Rename and partition claims only in a dedicated migrated database.
-- This is intentionally not applied automatically.

CREATE TABLE IF NOT EXISTS claims_partitioned(
    claim_id VARCHAR(64),
    employee_id VARCHAR(64) NOT NULL,
    expense_date DATE NOT NULL,
    category VARCHAR(16) NOT NULL,
    vendor VARCHAR(120),
    bill_number VARCHAR(80),
    amount NUMERIC(12,2),
    gst_number VARCHAR(20),
    trip_purpose VARCHAR(300),
    payload_json JSONB NOT NULL,
    raw_extracted_data JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (claim_id, expense_date)
) PARTITION BY RANGE (expense_date);

CREATE TABLE IF NOT EXISTS claims_2026_01 PARTITION OF claims_partitioned
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
