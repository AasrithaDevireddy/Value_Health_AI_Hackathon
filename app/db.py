import os, sqlite3, json
from pathlib import Path
from contextlib import contextmanager
DB_PATH=os.getenv('SQLITE_PATH',str(Path(__file__).resolve().parents[1]/'runtime'/'expense_checker.db'))
SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS claims(claim_id TEXT PRIMARY KEY,employee_id TEXT NOT NULL,expense_date TEXT NOT NULL,category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),vendor TEXT,bill_number TEXT,amount REAL CHECK(amount IS NULL OR amount>0),gst_number TEXT,trip_purpose TEXT,payload_json TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY AUTOINCREMENT,claim_id TEXT NOT NULL REFERENCES claims(claim_id),decision TEXT NOT NULL CHECK(decision IN ('APPROVE','REJECT','NEEDS_INFO')),rule_id TEXT NOT NULL,reason TEXT NOT NULL,confidence REAL NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT,claim_id TEXT NOT NULL,event TEXT NOT NULL,details_json TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS claims_history(id INTEGER PRIMARY KEY,employee_id TEXT NOT NULL,expense_date TEXT NOT NULL,vendor TEXT NOT NULL,bill_number TEXT NOT NULL,amount REAL NOT NULL CHECK(amount>0),category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')));
CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id,expense_date);
CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id,created_at);
'''
@contextmanager
def connection():
 Path(DB_PATH).parent.mkdir(parents=True,exist_ok=True)
 conn=sqlite3.connect(DB_PATH,timeout=30); conn.row_factory=sqlite3.Row; conn.execute('PRAGMA foreign_keys=ON'); conn.execute('PRAGMA journal_mode=WAL')
 try: yield conn; conn.commit()
 except Exception: conn.rollback(); raise
 finally: conn.close()
def init_db():
 with connection() as c: c.executescript(SCHEMA)
def add_indexes():
 with connection() as c:
  c.execute('CREATE INDEX IF NOT EXISTS idx_history_employee_date ON claims_history(employee_id,expense_date)')
  c.execute('CREATE INDEX IF NOT EXISTS idx_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)')
def is_duplicate(claim):
 with connection() as c:
  q='SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1'
  if c.execute(q,(claim.get('vendor'),claim.get('bill_number'),str(claim.get('expense_date')),claim.get('amount'))).fetchone(): return True
  q='SELECT 1 FROM claims WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1'
  return bool(c.execute(q,(claim.get('vendor'),claim.get('bill_number'),str(claim.get('expense_date')),claim.get('amount'))).fetchone())
def meal_total(employee_id,expense_date,amount):
 with connection() as c:
  row=c.execute("SELECT COALESCE(SUM(amount),0) total FROM claims WHERE employee_id=? AND expense_date=? AND category='MEAL'",(employee_id,str(expense_date))).fetchone()
  return float(row['total'] or 0)+float(amount)
def save_claim_and_decision(claim,result):
 with connection() as c:
  c.execute('INSERT INTO claims VALUES(?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(claim_id) DO UPDATE SET employee_id=excluded.employee_id,expense_date=excluded.expense_date,category=excluded.category,vendor=excluded.vendor,bill_number=excluded.bill_number,amount=excluded.amount,gst_number=excluded.gst_number,trip_purpose=excluded.trip_purpose,payload_json=excluded.payload_json',(claim['claim_id'],claim['employee_id'],str(claim['expense_date']),claim['category'],claim.get('vendor'),claim.get('bill_number'),claim.get('amount'),claim.get('gst_number'),claim.get('trip_purpose'),json.dumps(claim,default=str)))
  c.execute('INSERT INTO decisions(claim_id,decision,rule_id,reason,confidence) VALUES(?,?,?,?,?)',(claim['claim_id'],result.decision,result.rule_id,result.reason,result.confidence))
  c.execute('INSERT INTO audit_log(claim_id,event,details_json) VALUES(?,?,?)',(claim['claim_id'],'DECISION_CREATED',json.dumps({'decision':result.decision,'rule_id':result.rule_id,'reason':result.reason})))
def next_claim_id():
 with connection() as c:
  rows=c.execute("SELECT claim_id FROM claims WHERE claim_id GLOB 'CLM-[0-9]*'").fetchall()
  highest=0
  for row in rows:
   match=__import__('re').fullmatch(r'CLM-(\d+)', row['claim_id'] or '')
   if match: highest=max(highest,int(match.group(1)))
  return f"CLM-{highest+1:06d}"
def list_claims(limit=100):
 with connection() as c:
  rows=c.execute('SELECT c.*,d.decision,d.rule_id,d.reason,d.created_at decision_at FROM claims c LEFT JOIN decisions d ON d.id=(SELECT MAX(id) FROM decisions WHERE claim_id=c.claim_id) ORDER BY c.created_at DESC LIMIT ?',(limit,)).fetchall()
  return [dict(x) for x in rows]
def stats():
 with connection() as c:
  total=c.execute('SELECT COUNT(*) n FROM claims').fetchone()['n']
  by={r['decision']:r['n'] for r in c.execute('SELECT d.decision,COUNT(*) n FROM (SELECT claim_id,MAX(id) mid FROM decisions GROUP BY claim_id) x JOIN decisions d ON d.id=x.mid GROUP BY d.decision')}
  history=c.execute('SELECT COUNT(*) n FROM claims_history').fetchone()['n']
  return {'total_claims':total,'history_records':history,'decisions':by}
def query_plans():
 with connection() as c:
  q1=c.execute('EXPLAIN QUERY PLAN SELECT * FROM claims_history WHERE employee_id=? AND expense_date BETWEEN ? AND ?',('E001','2026-01-01','2026-12-31')).fetchall()
  q2=c.execute('EXPLAIN QUERY PLAN SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1',('Cafe','X','2026-01-01',100)).fetchall()
  return {'employee_date':[dict(r) for r in q1],'duplicate':[dict(r) for r in q2]}
