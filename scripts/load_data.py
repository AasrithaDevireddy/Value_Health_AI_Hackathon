import csv,sys
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import app.db as db
from app.db import init_db,connection,add_indexes

def main():
 init_db();p=ROOT/'data'/'claims_history.csv'
 if not p.exists():raise SystemExit('Missing data/claims_history.csv. Run python scripts/generate_data.py first.')
 with p.open(encoding='utf-8') as f,connection() as c:
  c.execute('DELETE FROM claims_history')
  rows=csv.DictReader(f);batch=[]
  for r in rows:
   batch.append((int(r['id']),r['employee_id'],(date.fromisoformat(r['expense_date']) if db.USE_POSTGRES else r['expense_date']),r['vendor'],r['bill_number'],float(r['amount']),r['category']))
   if len(batch)>=5000:c.executemany('INSERT INTO claims_history VALUES(?,?,?,?,?,?,?)',batch);batch=[]
  if batch:c.executemany('INSERT INTO claims_history VALUES(?,?,?,?,?,?,?)',batch)
 add_indexes();print('History loaded and indexes created.')
if __name__=='__main__':main()
