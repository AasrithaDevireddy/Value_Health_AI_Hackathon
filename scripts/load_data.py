import argparse
import csv
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app import db


def configure(args):
 db.DB_TYPE=args.db_type
 db.DATABASE_URL=args.database_url
 db.DB_PATH=args.sqlite_path
 db._backend=None
 db._backend_key=None

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--db-type',choices=['sqlite','postgresql','postgres'],default=None)
 parser.add_argument('--database-url',default=None)
 parser.add_argument('--sqlite-path',default=None)
 args=parser.parse_args()
 if args.db_type is not None: db.DB_TYPE=args.db_type
 if args.database_url is not None: db.DATABASE_URL=args.database_url
 if args.sqlite_path is not None: db.DB_PATH=args.sqlite_path
 db._backend=None
 db._backend_key=None
 db.init_db()
 p=ROOT/'data'/'claims_history.csv'
 if not p.exists():raise SystemExit('Missing data/claims_history.csv. Run python scripts/generate_data.py first.')
 backend=db.get_backend()
 if isinstance(backend, __import__('app.database.sqlite',fromlist=['SQLiteBackend']).SQLiteBackend):
  with backend.connection() as c:
   c.execute('DELETE FROM claims_history')
   with p.open(encoding='utf-8') as f:
    rows=csv.DictReader(f);batch=[]
    for r in rows:
     batch.append((int(r['id']),r['employee_id'],r['expense_date'],r['vendor'],r['bill_number'],float(r['amount']),r['category']))
     if len(batch)>=5000:c.executemany('INSERT INTO claims_history (id,employee_id,expense_date,vendor,bill_number,amount,category) VALUES(?,?,?,?,?,?,?)',batch);batch=[]
    if batch:c.executemany('INSERT INTO claims_history (id,employee_id,expense_date,vendor,bill_number,amount,category) VALUES(?,?,?,?,?,?,?)',batch)
 else:
  import psycopg
  with backend.connection() as c:
   c.execute('TRUNCATE TABLE claims_history')
   with p.open(encoding='utf-8') as f:
    rows=csv.DictReader(f);batch=[]
    for r in rows:
     batch.append((int(r['id']),r['employee_id'],r['expense_date'],r['vendor'],r['bill_number'],float(r['amount']),r['category']))
     if len(batch)>=5000:c.executemany('INSERT INTO claims_history (id,employee_id,expense_date,vendor,bill_number,amount,category) VALUES(%s,%s,%s,%s,%s,%s,%s)',batch);batch=[]
    if batch:c.executemany('INSERT INTO claims_history (id,employee_id,expense_date,vendor,bill_number,amount,category) VALUES(%s,%s,%s,%s,%s,%s,%s)',batch)
 db.add_indexes()
 print('History loaded and indexes created.')
if __name__=='__main__':main()
