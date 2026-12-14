import csv,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.policy import decide

def main():
 data=ROOT/'data';claims=list(csv.DictReader((data/'claims_dev.csv').open(encoding='utf-8')));labels={r['claim_id']:r for r in csv.DictReader((data/'dev_labels.csv').open(encoding='utf-8'))}
 seen=set();pred=[]
 for c in claims:
  for k in ('amount',):c[k]=float(c[k]) if c[k] else None
  c['unclear_total']=str(c['unclear_total']).lower()=='true';c['airport_trip']=str(c['airport_trip']).lower()=='true';c['prior_approval']=str(c['prior_approval']).lower()=='true';c['nights']=int(c['nights'] or 1)
  key=(str(c.get('vendor') or '').lower(),c.get('bill_number'),c.get('expense_date'),c.get('amount'))
  dup=bool(c.get('vendor') and c.get('bill_number') and key in seen)
  if c.get('vendor') and c.get('bill_number') and c.get('amount') and c.get('expense_date'):seen.add(key)
  total=c.get('amount') if c['category']=='MEAL' else None
  o=decide(c,duplicate=dup,meal_day_total=total);pred.append({'claim_id':c['claim_id'],'decision':o.decision,'rule_id':o.rule_id})
 exact=sum(p['decision']==labels[p['claim_id']]['decision'] and p['rule_id']==labels[p['claim_id']]['rule_id'] for p in pred)/max(1,len(pred))
 decacc=sum(p['decision']==labels[p['claim_id']]['decision'] for p in pred)/max(1,len(pred))
 cm={}
 for p in pred:
  t=labels[p['claim_id']]['decision'];cm.setdefault(t,{});cm[t][p['decision']]=cm[t].get(p['decision'],0)+1
 out={'rows':len(pred),'decision_accuracy':round(decacc,4),'decision_and_rule_accuracy':round(exact,4),'confusion_counts':cm,'note':'Synthetic dev labels are rule-generated. Treat as pipeline validation, not independent real-world performance.'}
 (ROOT/'reports').mkdir(exist_ok=True);(ROOT/'reports'/'dev_evaluation.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
