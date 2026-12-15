import os, sqlite3, json, re
from datetime import date
from pathlib import Path
from contextlib import contextmanager
DATABASE_URL=os.getenv('DATABASE_URL','').strip()
DB_PATH=os.getenv('SQLITE_PATH',str(Path(__file__).resolve().parents[1]/'runtime'/'expense_checker.db'))
USE_POSTGRES=DATABASE_URL.startswith(('postgres://','postgresql://'))
SQLITE_SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS claims(claim_id TEXT PRIMARY KEY,employee_id TEXT NOT NULL,expense_date TEXT NOT NULL,category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),vendor TEXT,bill_number TEXT,amount REAL CHECK(amount IS NULL OR amount>0),gst_number TEXT,trip_purpose TEXT,payload_json TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY AUTOINCREMENT,claim_id TEXT NOT NULL REFERENCES claims(claim_id),decision TEXT NOT NULL CHECK(decision IN ('APPROVE','REJECT','NEEDS_INFO')),rule_id TEXT NOT NULL,reason TEXT NOT NULL,confidence REAL NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT,claim_id TEXT NOT NULL,event TEXT NOT NULL,details_json TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS claims_history(id INTEGER PRIMARY KEY,employee_id TEXT NOT NULL,expense_date TEXT NOT NULL,vendor TEXT NOT NULL,bill_number TEXT NOT NULL,amount REAL NOT NULL CHECK(amount>0),category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')));
CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id,expense_date);
CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id,created_at);
"""
POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS claims(claim_id TEXT PRIMARY KEY,employee_id TEXT NOT NULL,expense_date DATE NOT NULL,category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')),vendor TEXT,bill_number TEXT,amount DOUBLE PRECISION CHECK(amount IS NULL OR amount>0),gst_number TEXT,trip_purpose TEXT,payload_json JSONB NOT NULL,created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS decisions(id BIGSERIAL PRIMARY KEY,claim_id TEXT NOT NULL REFERENCES claims(claim_id),decision TEXT NOT NULL CHECK(decision IN ('APPROVE','REJECT','NEEDS_INFO')),rule_id TEXT NOT NULL,reason TEXT NOT NULL,confidence DOUBLE PRECISION NOT NULL,created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS audit_log(id BIGSERIAL PRIMARY KEY,claim_id TEXT NOT NULL,event TEXT NOT NULL,details_json JSONB NOT NULL,created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS claims_history(id BIGINT PRIMARY KEY,employee_id TEXT NOT NULL,expense_date DATE NOT NULL,vendor TEXT NOT NULL,bill_number TEXT NOT NULL,amount DOUBLE PRECISION NOT NULL CHECK(amount>0),category TEXT NOT NULL CHECK(category IN ('MEAL','CAB','HOTEL','TRAIN')));
CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id,expense_date);
CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id,created_at);
"""
class PGConnection:
    def __init__(self, conn): self.conn=conn
    def execute(self, sql, params=()): return self.conn.execute(sql.replace('?', '%s'), params)
    def executemany(self, sql, params): return self.conn.executemany(sql.replace('?', '%s'), params)
    def executescript(self, script):
        for stmt in script.split(';'):
            if stmt.strip() and not stmt.strip().startswith('PRAGMA'): self.conn.execute(stmt)
    def commit(self): self.conn.commit()
    def rollback(self): self.conn.rollback()
    def close(self): self.conn.close()
@contextmanager
def connection():
    if USE_POSTGRES:
        import psycopg
        from psycopg.rows import dict_row
        conn=PGConnection(psycopg.connect(DATABASE_URL,row_factory=dict_row))
    else:
        Path(DB_PATH).parent.mkdir(parents=True,exist_ok=True)
        conn=sqlite3.connect(DB_PATH,timeout=30); conn.row_factory=sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON'); conn.execute('PRAGMA journal_mode=WAL')
    try: yield conn; conn.commit()
    except Exception: conn.rollback(); raise
    finally: conn.close()
def init_db():
    with connection() as c:
        c.executescript(POSTGRES_SCHEMA if USE_POSTGRES else SQLITE_SCHEMA)
        if USE_POSTGRES: c.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)')
        else: c.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)')
def add_indexes():
    with connection() as c:
        c.execute('CREATE INDEX IF NOT EXISTS idx_history_employee_date ON claims_history(employee_id,expense_date)')
        if USE_POSTGRES: c.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)')
        else: c.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)')
def _db_date(value):
    if USE_POSTGRES:
        return value if isinstance(value,date) else date.fromisoformat(str(value))
    return str(value)

def is_duplicate(claim):
    with connection() as c:
        q='SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1'
        if c.execute(q,(claim.get('vendor'),claim.get('bill_number'),_db_date(claim.get('expense_date')),claim.get('amount'))).fetchone(): return True
        q='SELECT 1 FROM claims WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1'
        return bool(c.execute(q,(claim.get('vendor'),claim.get('bill_number'),_db_date(claim.get('expense_date')),claim.get('amount'))).fetchone())
def meal_total(employee_id,expense_date,amount):
    with connection() as c:
        row=c.execute("SELECT employee_id,expense_date,SUM(amount) total FROM claims WHERE employee_id=? AND expense_date=? AND category='MEAL' GROUP BY employee_id,expense_date",(employee_id,_db_date(expense_date))).fetchone()
        return float((row['total'] if row else 0) or 0)+float(amount)
def save_claim_and_decision(claim,result):
    with connection() as c:
        payload=json.dumps(claim,default=str); details=json.dumps({'decision':result.decision,'rule_id':result.rule_id,'reason':result.reason})
        if USE_POSTGRES:
            c.execute('INSERT INTO claims VALUES(?,?,?,?,?,?,?,?,?,?::jsonb,CURRENT_TIMESTAMP) ON CONFLICT(claim_id) DO UPDATE SET employee_id=excluded.employee_id,expense_date=excluded.expense_date,category=excluded.category,vendor=excluded.vendor,bill_number=excluded.bill_number,amount=excluded.amount,gst_number=excluded.gst_number,trip_purpose=excluded.trip_purpose,payload_json=excluded.payload_json',(claim['claim_id'],claim['employee_id'],_db_date(claim['expense_date']),claim['category'],claim.get('vendor'),claim.get('bill_number'),claim.get('amount'),claim.get('gst_number'),claim.get('trip_purpose'),payload))
            c.execute('INSERT INTO decisions(claim_id,decision,rule_id,reason,confidence) VALUES(?,?,?,?,?)',(claim['claim_id'],result.decision,result.rule_id,result.reason,result.confidence))
            c.execute('INSERT INTO audit_log(claim_id,event,details_json) VALUES(?,?,?::jsonb)',(claim['claim_id'],'DECISION_CREATED',details))
        else:
            c.execute('INSERT INTO claims VALUES(?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(claim_id) DO UPDATE SET employee_id=excluded.employee_id,expense_date=excluded.expense_date,category=excluded.category,vendor=excluded.vendor,bill_number=excluded.bill_number,amount=excluded.amount,gst_number=excluded.gst_number,trip_purpose=excluded.trip_purpose,payload_json=excluded.payload_json',(claim['claim_id'],claim['employee_id'],_db_date(claim['expense_date']),claim['category'],claim.get('vendor'),claim.get('bill_number'),claim.get('amount'),claim.get('gst_number'),claim.get('trip_purpose'),payload))
            c.execute('INSERT INTO decisions(claim_id,decision,rule_id,reason,confidence) VALUES(?,?,?,?,?)',(claim['claim_id'],result.decision,result.rule_id,result.reason,result.confidence))
            c.execute('INSERT INTO audit_log(claim_id,event,details_json) VALUES(?,?,?)',(claim['claim_id'],'DECISION_CREATED',details))
def next_claim_id():
    with connection() as c:
        rows=c.execute("SELECT claim_id FROM claims WHERE claim_id LIKE 'CLM-%'").fetchall(); highest=0
        for row in rows:
            m=re.fullmatch(r'CLM-(\d+)',row['claim_id'] or '')
            if m: highest=max(highest,int(m.group(1)))
        return f'CLM-{highest+1:06d}'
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
        if USE_POSTGRES:
            q1=c.execute('EXPLAIN (ANALYZE, FORMAT JSON) SELECT * FROM claims_history WHERE employee_id=? AND expense_date BETWEEN ? AND ?',('E001',date(2026,1,1) if USE_POSTGRES else '2026-01-01',date(2026,12,31) if USE_POSTGRES else '2026-12-31')).fetchone()
            q2=c.execute('EXPLAIN (ANALYZE, FORMAT JSON) SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1',('Cafe','X',date(2026,1,1) if USE_POSTGRES else '2026-01-01',100)).fetchone()
            return {'database':'postgresql','employee_date':q1,'duplicate':q2}
        q1=c.execute('EXPLAIN QUERY PLAN SELECT * FROM claims_history WHERE employee_id=? AND expense_date BETWEEN ? AND ?',('E001',date(2026,1,1) if USE_POSTGRES else '2026-01-01',date(2026,12,31) if USE_POSTGRES else '2026-12-31')).fetchall()
        q2=c.execute('EXPLAIN QUERY PLAN SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1',('Cafe','X',date(2026,1,1) if USE_POSTGRES else '2026-01-01',100)).fetchall()
        return {'database':'sqlite','employee_date':[dict(r) for r in q1],'duplicate':[dict(r) for r in q2]}
