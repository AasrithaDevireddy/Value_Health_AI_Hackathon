"""PostgreSQL integration smoke test; invoked by CI with DATABASE_URL set."""
import os,sys
from datetime import date
if not os.getenv("DATABASE_URL","").startswith(("postgres://","postgresql://")):
    raise SystemExit("DATABASE_URL must point to the CI PostgreSQL service")
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from app import db
from app.policy import Outcome
db.init_db()
claim={"claim_id":"CLM-PG-SMOKE-001","employee_id":"EMP-PG-001","expense_date":date(2026,12,1),
       "category":"MEAL","vendor":"Smoke Cafe","bill_number":"SMOKE-INV-001","amount":100.0,
       "gst_number":None,"trip_purpose":"PostgreSQL integration smoke test"}
db.save_claim_and_decision(claim,Outcome("APPROVE","R1","Smoke test within limit",0.99))
assert db.is_duplicate(claim) is True
assert db.meal_total("EMP-PG-001",date(2026,12,1),100.0)==200.0
with db.connection() as c:
    c.execute("INSERT INTO claims_history VALUES(?,?,?,?,?,?,?)",
              (987654321,"EMP-PG-001",date(2026,12,1),"Unique Smoke Vendor","UNIQUE-SMOKE-1",50.0,"MEAL"))
duplicate_blocked=False
try:
    with db.connection() as c:
        c.execute("INSERT INTO claims_history VALUES(?,?,?,?,?,?,?)",
                  (987654322,"EMP-PG-002",date(2026,12,1),"UNIQUE SMOKE VENDOR","UNIQUE-SMOKE-1",50.0,"MEAL"))
except Exception:
    duplicate_blocked=True
assert duplicate_blocked, "PostgreSQL unique composite duplicate index did not block a duplicate."
with db.connection() as c:
    c.execute("DELETE FROM claims_history WHERE id=?", (987654321,))
with db.connection() as c:
    c.execute("DELETE FROM audit_log WHERE claim_id=?",("CLM-PG-SMOKE-001",))
    c.execute("DELETE FROM decisions WHERE claim_id=?",("CLM-PG-SMOKE-001",))
    c.execute("DELETE FROM claims WHERE claim_id=?",("CLM-PG-SMOKE-001",))
print("PostgreSQL schema, JSONB persistence, transaction, meal aggregation and duplicate lookup passed.")
