CREATE TABLE IF NOT EXISTS claims(
    claim_id VARCHAR(64) PRIMARY KEY,
    employee_id VARCHAR(64) NOT NULL,
    expense_date DATE NOT NULL,
    category VARCHAR(16) NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),
    vendor VARCHAR(120),
    bill_number VARCHAR(80),
    amount NUMERIC(12,2) CHECK(amount IS NULL OR amount>0),
    gst_number VARCHAR(20),
    trip_purpose VARCHAR(300),
    payload_json JSONB NOT NULL,
    raw_extracted_data JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS decisions(
    id BIGSERIAL PRIMARY KEY,
    claim_id VARCHAR(64) NOT NULL REFERENCES claims(claim_id),
    decision VARCHAR(16) NOT NULL CHECK(decision IN ('APPROVE','REJECT','NEEDS_INFO')),
    rule_id VARCHAR(16) NOT NULL,
    reason TEXT NOT NULL,
    confidence NUMERIC(5,4) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log(
    id BIGSERIAL PRIMARY KEY,
    claim_id VARCHAR(64) NOT NULL,
    event VARCHAR(64) NOT NULL,
    details_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS claims_history(
    id BIGINT PRIMARY KEY,
    employee_id VARCHAR(64) NOT NULL,
    expense_date DATE NOT NULL,
    vendor VARCHAR(120) NOT NULL,
    bill_number VARCHAR(80) NOT NULL,
    amount NUMERIC(12,2) NOT NULL CHECK(amount>0),
    category VARCHAR(16) NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),
    raw_extracted_data JSONB
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate_bill
    ON claims_history (lower(vendor), bill_number, expense_date, amount);
