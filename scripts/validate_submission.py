"""Validate submission data integrity without reading private held-out labels."""
import csv,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def rows(p):
 with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def main():
 d=ROOT/"data"; dev=rows(d/"claims_dev.csv"); test=rows(d/"claims_test.csv"); hist=rows(d/"claims_history.csv")
 dl=rows(d/"dev_labels.csv"); pred=rows(ROOT/"predictions_test.csv")
 errors=[]
 if len(test)<30:errors.append("held-out test split must contain at least 30 claims")
 if len(hist)<50000:errors.append("history must contain at least 50,000 rows")
 if len({r["claim_id"] for r in dev+test})!=len(dev)+len(test):errors.append("claim IDs are not unique across splits")
 if {r["claim_id"] for r in dev}!={r["claim_id"] for r in dl}:errors.append("development labels do not exactly match development claim IDs")
 if {r["claim_id"] for r in test}!={r["claim_id"] for r in pred}:errors.append("predictions do not exactly match held-out test claim IDs")
 if len(pred)!=len(test):errors.append("prediction count differs from held-out test count")
 if (d/"private_test_labels.csv").exists(): print("NOTE: private labels exist locally; ensure they remain gitignored and are never used for tuning.")
 manifest={"seed":20261214,"dev_rows":len(dev),"test_rows":len(test),"history_rows":len(hist),
           "claims_test_sha256":hashlib.sha256((d/"claims_test.csv").read_bytes()).hexdigest(),
           "predictions_rows":len(pred),"private_labels_read":False}
 (ROOT/"reports").mkdir(exist_ok=True);(ROOT/"reports/data_validation.json").write_text(json.dumps({"manifest":manifest,"errors":errors},indent=2))
 print(json.dumps({"manifest":manifest,"errors":errors},indent=2))
 if errors: raise SystemExit(1)
if __name__=="__main__":main()
