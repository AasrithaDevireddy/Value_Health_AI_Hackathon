"""Capture before/after query plans on the configured database."""
import argparse,json,sys
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app import db
def explain(c,sql,args):
 if db.USE_POSTGRES:
  row=c.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+sql,args).fetchone()
  return row
 return [dict(x) for x in c.execute("EXPLAIN QUERY PLAN "+sql,args).fetchall()]
def main():
 p=argparse.ArgumentParser();p.add_argument("--before-after",action="store_true",help="Drop/recreate only history indexes; use a disposable database");a=p.parse_args()
 q1="SELECT * FROM claims_history WHERE employee_id=? AND expense_date BETWEEN ? AND ?"
 q2="SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1"
 params1=("E0001",date(2025,1,1) if db.USE_POSTGRES else "2025-01-01",date(2026,12,31) if db.USE_POSTGRES else "2026-12-31");params2=("Northstar Cafe","HIST-00000001",date(2025,1,1) if db.USE_POSTGRES else "2025-01-01",100.0)
 if a.before_after:
  with db.connection() as c:
   c.execute("DROP INDEX IF EXISTS idx_history_employee_date")
   c.execute("DROP INDEX IF EXISTS idx_history_duplicate")
   c.execute("DROP INDEX IF EXISTS uq_history_duplicate")
 with db.connection() as c:
  before={"employee_date":explain(c,q1,params1),"duplicate":explain(c,q2,params2)}
 db.add_indexes()
 with db.connection() as c:
  after={"employee_date":explain(c,q1,params1),"duplicate":explain(c,q2,params2)}
 out={"database":"postgresql" if db.USE_POSTGRES else "sqlite","history_indexes_before":before,"history_indexes_after":after,
      "note":"Plans are measured on the database configured for this run. Inspect the actual plan nodes; the optimizer may choose a sequential scan when selective indexes are not beneficial."}
 path=ROOT/"reports/query_plans.json";path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(out,indent=2,default=str));print(path);print(json.dumps(out,indent=2,default=str))
if __name__=="__main__":main()
