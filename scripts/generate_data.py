"""Reproducible synthetic dataset generator. No real people, vendors or receipts."""
import csv,random,argparse,hashlib,json
from pathlib import Path
from datetime import date,timedelta
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'data'; SEED=20261214
VENDORS=['Northstar Cafe','Metro Mobility','Cedar Residency','Regional Rail Demo','Bluebird Bistro','Demo Airport Cars','Harbor Suites','Central Diner','Sample Transit']
CATS=['MEAL','CAB','HOTEL','TRAIN']
def write_csv(path,rows,fields):
 with path.open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def label(c,seen,meal_totals):
 if any(c.get(k) in (None,'') for k in ['vendor','bill_number','amount','expense_date']):return 'NEEDS_INFO','R5'
 if c['unclear_total']:return 'NEEDS_INFO','R5'
 if not c.get('trip_purpose'):return 'NEEDS_INFO','R7'
 key=(c['vendor'].lower(),c['bill_number'],c['expense_date'],float(c['amount']))
 if key in seen:return 'REJECT','R6'
 seen.add(key)
 from datetime import date as _date
 if c['category']=='MEAL':
  key_meal=(c['employee_id'],c['expense_date']);meal_totals[key_meal]=meal_totals.get(key_meal,0)+float(c['amount'])
 if _date.fromisoformat(c['expense_date']).weekday() >= 5 and not c.get('manager_note'):return 'NEEDS_INFO','R8'
 if c.get('trip_type')=='INTERNATIONAL' and not c.get('prior_approval'):return 'NEEDS_INFO','R9'
 if c['category']=='MEAL':
  return ('REJECT','R1') if meal_totals[key_meal]>800 else ('APPROVE','R1')
 if c['category']=='CAB':
  if not c.get('expense_time') and not c['airport_trip']:return 'NEEDS_INFO','R2'
  h=int((c.get('expense_time') or '12:00').split(':')[0]);return ('APPROVE','R2') if c['airport_trip'] or h>21 else ('REJECT','R2')
 if c['category']=='HOTEL':return ('NEEDS_INFO','R3') if c['amount']/c['nights']>4000 and not c['prior_approval'] else ('APPROVE','R3')
 return 'APPROVE','R4'
def make_claim(i,rng):
 cat=CATS[(i-1)%4]; d=date(2026,1,1)+timedelta(days=rng.randrange(330)); amount=round(rng.uniform(180,2600),2)
 c={'claim_id':f'CLM-{i:05d}','employee_id':f'E{rng.randrange(1,81):04d}','employee_grade':rng.choice(['G1','G2','G3','G4']),'trip_purpose':rng.choice(['Client meeting','Site inspection','Business conference','Vendor review','']), 'expense_date':d.isoformat(),'category':cat,'vendor':rng.choice(VENDORS),'bill_number':f'INV-{i:06d}','amount':amount,'gst_number':'29ABCDE1234F1Z5','trip_type':'DOMESTIC','trip_id':f'TRIP-{rng.randrange(1,180):04d}','prior_approval':False,'airport_trip':False,'expense_time':'18:30','manager_note':'','nights':1,'unclear_total':False}
 if cat=='MEAL':c['amount']=round(rng.uniform(250,1150),2)
 elif cat=='CAB':c.update(airport_trip=(i%7==0),expense_time='22:15' if i%3==0 else ('20:59' if i%11==0 else '18:30'))
 elif cat=='HOTEL':c.update(nights=rng.choice([1,2,3,4]),amount=round(rng.uniform(2200,18000),2),prior_approval=(i%9==0))
 # Deterministic but distributed evidence-quality and policy edge cases.
 if i%47==0:c['vendor']=None
 if i%53==0:c['bill_number']=None
 if i%59==0:c['amount']=None
 if i%61==0:c['unclear_total']=True
 if i%43==0:c['trip_purpose']=''
 if i%67==0:c['gst_number']=None
 if i%71==0 and cat=='CAB':c['expense_time']=None;c['airport_trip']=False
 if i%73==0 and cat=='HOTEL':c['nights']=0 # invalid source edge case; normalize as missing-info upstream
 if c['nights']==0:c['nights']=1;c['unclear_total']=True
 # New proposed kickoff scenarios: weekend documentation and international approval.
 if i % 13 == 0:
  c['expense_date'] = '2026-01-03'  # Saturday
  c['manager_note'] = '' if i % 26 == 0 else 'Weekend client deployment support'
 if i % 17 == 0:
  c['trip_type'] = 'INTERNATIONAL'
  c['prior_approval'] = (i % 34 == 0)
 return c

def make_receipt_samples(claims, receipts):
 try:
  from reportlab.pdfgen import canvas
  from reportlab.lib.pagesizes import A6
  from PIL import Image, ImageDraw, ImageFont
  import io
 except ImportError as exc:
  print('Receipt PDF/image samples skipped; install reportlab and Pillow:', exc); return
 for idx,c in enumerate(claims):
  lines=[c['vendor'] or 'UNKNOWN VENDOR','SYNTHETIC DEMO RECEIPT - NOT A REAL TAX INVOICE',f"Invoice No: {c['bill_number'] or 'MISSING'}",f"Date: {c['expense_date']}",f"Category: {c['category']}",f"Total: INR {c['amount'] if c['amount'] is not None else 'UNCLEAR'}",f"GSTIN: {c['gst_number'] or 'MISSING'}"]
  if c['category']=='CAB': lines.append('Time: 22:15' if c.get('airport_trip') else 'Time: 18:30')
  if c.get('airport_trip'): lines.append('Airport transfer')
  if c.get('prior_approval'): lines.append('Prior approval documented')
  if idx < 40:
   path=receipts/f"{c['claim_id']}.pdf"; buf=io.BytesIO(); cv=canvas.Canvas(buf,pagesize=A6); y=390
   for line in lines: cv.drawString(24,y,line[:70]); y-=22
   cv.save(); path.write_bytes(buf.getvalue())
  elif idx < 80:
   im=Image.new('RGB',(1200,900),'white'); d=ImageDraw.Draw(im); y=70
   try: font=ImageFont.truetype('DejaVuSans.ttf',30)
   except OSError: font=ImageFont.load_default()
   for line in lines: d.text((55,y),line,fill='black',font=font); y+=100
   im.save(receipts/f"{c['claim_id']}.png")

def main():
 p=argparse.ArgumentParser();p.add_argument('--claims',type=int,default=2500);p.add_argument('--history',type=int,default=250000);a=p.parse_args();rng=random.Random(SEED)
 claims=[make_claim(i,rng) for i in range(1,a.claims+1)]
 # Deliberate daily meal-cap pairs in dev and held-out splits.
 pair_starts=[200,400,600,800,1000,1200,1400,1600,1800,2000,2200,2400]
 for start_i in pair_starts:
  if start_i+1 < len(claims):
   for offset,amt in ((0,450.0),(1,400.0)):
    row=claims[start_i+offset]
    row.update(employee_id=f'EPAIR{start_i:04d}',expense_date='2026-01-05',category='MEAL',
      amount=amt,vendor=f'Pair Cafe {start_i}',bill_number=f'PAIR-{start_i}-{offset}',
      trip_purpose='Paired synthetic daily meal-cap scenario',trip_type='DOMESTIC',
      manager_note='',airport_trip=False,prior_approval=False,unclear_total=False)
 # Include deliberate duplicate invoice pairs in the synthetic population.
 for i in range(120, min(a.claims,180), 20):
  src=claims[i-2]; dst=claims[i-1]
  for k in ('vendor','bill_number','expense_date','amount','category','trip_purpose','unclear_total'):dst[k]=src[k]
 test_n=max(30,round(a.claims*.30));dev=claims[:-test_n];test=claims[-test_n:]
 fields=list(claims[0]); receipts=OUT/'receipts';receipts.mkdir(parents=True,exist_ok=True)
 for old in receipts.iterdir():
  if old.is_file(): old.unlink()
 for c in claims:
  receipt=f"{c['vendor'] or 'UNKNOWN VENDOR'}\nSYNTHETIC DEMO RECEIPT - NOT A REAL TAX INVOICE\nInvoice No: {c['bill_number'] or 'MISSING'}\nDate: {c['expense_date']}\nCategory: {c['category']}\nTotal: INR {c['amount'] if c['amount'] is not None else 'UNCLEAR'}\nGSTIN: {c['gst_number'] or 'MISSING'}\n"
  (receipts/f"{c['claim_id']}.txt").write_text(receipt,encoding='utf-8')
 write_csv(OUT/'claims_dev.csv',dev,fields);write_csv(OUT/'claims_test.csv',test,fields)
 manifest={'seed':SEED,'dev_rows':len(dev),'test_rows':len(test),
           'claims_test_sha256':hashlib.sha256((OUT/'claims_test.csv').read_bytes()).hexdigest(),
           'test_labels_private_local_only':True}
 (OUT/'test_split_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 # Create a representative, mixed-format receipt pack (PDF + image + text).
 make_receipt_samples(claims[:120], receipts)
 # Labels are generated from an explicit rule oracle; test labels stay local and gitignored.
 seen=set();meal_totals={};dev_labels=[]
 for c in dev:
  dec,rule=label(c,seen,meal_totals);dev_labels.append({'claim_id':c['claim_id'],'decision':dec,'rule_id':rule})
 seen=set();meal_totals={};test_labels=[]
 for c in test:
  dec,rule=label(c,seen,meal_totals);test_labels.append({'claim_id':c['claim_id'],'decision':dec,'rule_id':rule})
 write_csv(OUT/'dev_labels.csv',dev_labels,['claim_id','decision','rule_id']);write_csv(OUT/'private_test_labels.csv',test_labels,['claim_id','decision','rule_id'])
 hist=[];start=date(2024,1,1)
 for i in range(1,a.history+1):
  cat=rng.choice(CATS);hist.append({'id':i,'employee_id':f'E{rng.randrange(1,1001):04d}','expense_date':(start+timedelta(days=rng.randrange(1000))).isoformat(),'vendor':rng.choice(VENDORS),'bill_number':f'HIST-{i:08d}','amount':round(rng.uniform(100,18000),2),'category':cat})
 write_csv(OUT/'claims_history.csv',hist,['id','employee_id','expense_date','vendor','bill_number','amount','category'])
 print(f'Seed={SEED}; claims={a.claims}; dev={len(dev)}; heldout={len(test)}; history={len(hist)}')
if __name__=='__main__':main()
