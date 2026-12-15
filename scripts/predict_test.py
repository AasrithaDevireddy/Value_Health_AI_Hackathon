"""Generate one deterministic prediction per sealed test input; never reads private labels."""
import csv,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.policy import decide
def truthy(x): return str(x).lower() in ("true","1","yes")
def main():
 claims=list(csv.DictReader((ROOT/"data/claims_test.csv").open(encoding="utf-8")));seen=set();out=[];meal_totals={}
 for c in claims:
  c["amount"]=float(c["amount"]) if c.get("amount") else None
  for k in ("airport_trip","prior_approval","unclear_total"): c[k]=truthy(c.get(k))
  c["nights"]=int(c.get("nights") or 1)
  key=(str(c.get("vendor") or "").lower(),c.get("bill_number"),c.get("expense_date"),c.get("amount"))
  dup=bool(c.get("vendor") and c.get("bill_number") and key in seen)
  if c.get("vendor") and c.get("bill_number") and c.get("amount") is not None: seen.add(key)
  o=decide(c,duplicate=dup,meal_day_total=c.get("amount") if c["category"]=="MEAL" else None)
  out.append({"claim_id":c["claim_id"],"decision":o.decision,"rule_id":o.rule_id,"reason":o.reason})
 with (ROOT/"predictions_test.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=["claim_id","decision","rule_id","reason"]);w.writeheader();w.writerows(out)
 print(f"Wrote {len(out)} predictions; private labels were not opened.")
if __name__=="__main__":main()
