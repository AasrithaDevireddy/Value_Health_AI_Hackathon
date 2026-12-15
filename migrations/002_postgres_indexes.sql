-- Supporting indexes for the two measured high-frequency access patterns.
CREATE INDEX IF NOT EXISTS idx_history_employee_date ON claims_history(employee_id, expense_date);
CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate
  ON claims_history(lower(vendor), bill_number, expense_date, amount);
CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id, expense_date);
CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id, created_at);
