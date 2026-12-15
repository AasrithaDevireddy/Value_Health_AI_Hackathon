PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS claims(
    claim_id TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL,
    expense_date TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),
    vendor TEXT,
    bill_number TEXT,
    amount REAL CHECK(amount IS NULL OR amount>0),
    gst_number TEXT,
    trip_purpose TEXT,
    payload_json TEXT NOT NULL,
    raw_extracted_data TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS decisions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL REFERENCES claims(claim_id),
    decision TEXT NOT NULL CHECK(decision IN ('APPROVE','REJECT','NEEDS_INFO')),
    rule_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    confidence REAL NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    event TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS claims_history(
    id INTEGER PRIMARY KEY,
    employee_id TEXT NOT NULL,
    expense_date TEXT NOT NULL,
    vendor TEXT NOT NULL,
    bill_number TEXT NOT NULL,
    amount REAL NOT NULL CHECK(amount>0),
    category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),
    raw_extracted_data TEXT
);

CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id,expense_date);
CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id,created_at);
