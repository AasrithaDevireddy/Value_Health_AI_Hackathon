"""Dev-set evaluation against seeded synthetic oracle labels; not real-world performance."""
import csv,sys,json,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.policy import decide
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
def truthy(x): return str(x).lower() in ("true","1","yes")
def main():
 claims=list(csv.DictReader((ROOT/"data/claims_dev.csv").open(encoding="utf-8")))
 labels={r["claim_id"]:r for r in csv.DictReader((ROOT/"data/dev_labels.csv").open(encoding="utf-8"))}
 seen=set(); preds=[]; meal_totals={}
 for c in claims:
  c["amount"]=float(c["amount"]) if c["amount"] else None
  for k in ("unclear_total","airport_trip","prior_approval"): c[k]=truthy(c.get(k))
  c["nights"]=int(c.get("nights") or 1)
  required_ok=all(c.get(k) not in (None,"") for k in ("vendor","bill_number","amount","expense_date"))
  evidence_ok=required_ok and not c["unclear_total"] and bool(c.get("trip_purpose"))
  key=(str(c.get("vendor") or "").lower(),c.get("bill_number"),c.get("expense_date"),c.get("amount"))
  dup=bool(evidence_ok and key in seen)
  if evidence_ok and not dup: seen.add(key)
  total=None
  if evidence_ok and not dup and c["category"]=="MEAL" and c["amount"]:
   mk=(c["employee_id"],c["expense_date"]);meal_totals[mk]=meal_totals.get(mk,0)+c["amount"];total=meal_totals[mk]
  o=decide(c,duplicate=dup,meal_day_total=total)
  preds.append((c["claim_id"],o.decision,o.rule_id))
 y=[labels[i]["decision"] for i,_,_ in preds]; yp=[d for _,d,_ in preds]
 classes=["APPROVE","REJECT","NEEDS_INFO"]
 counts=collections.Counter(y); majority=counts.most_common(1)[0][0] if counts else "NEEDS_INFO"
 correct=sum(a==b for a,b in zip(y,yp)); base=sum(a==majority for a in y)
 per={}
 for cl in classes:
  tp=sum(a==cl and b==cl for a,b in zip(y,yp)); fp=sum(a!=cl and b==cl for a,b in zip(y,yp)); fn=sum(a==cl and b!=cl for a,b in zip(y,yp))
  pr=tp/(tp+fp) if tp+fp else 0; rc=tp/(tp+fn) if tp+fn else 0
  per[cl]={"precision":round(pr,4),"recall":round(rc,4),"f1":round(2*pr*rc/(pr+rc),4) if pr+rc else 0,"support":counts[cl]}
 errors=[]
 for claim_id,pred_dec,pred_rule in preds:
  truth=labels[claim_id]
  if pred_dec!=truth["decision"] or pred_rule!=truth["rule_id"]:
   errors.append({"claim_id":claim_id,"actual_decision":truth["decision"],"predicted_decision":pred_dec,
                  "actual_rule":truth["rule_id"],"predicted_rule":pred_rule})
 with (ROOT/"reports/dev_error_analysis.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=["claim_id","actual_decision","predicted_decision","actual_rule","predicted_rule"]);w.writeheader();w.writerows(errors)
 with (ROOT/"predictions_dev.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=["claim_id","decision","rule_id"]);w.writeheader()
  w.writerows({"claim_id":i,"decision":d,"rule_id":r} for i,d,r in preds)
 out={"evaluation_split":"development","rows":len(preds),"error_count":len(errors),"decision_accuracy":round(correct/len(preds),4) if preds else 0,
 "majority_class_baseline":majority,"baseline_accuracy":round(base/len(y),4) if y else 0,
 "accuracy_lift_vs_baseline":round(correct/len(y)-base/len(y),4) if y else 0,
 "macro_f1":round(sum(per[c]["f1"] for c in classes)/len(classes),4),"per_class":per,
 "decision_and_rule_accuracy":round(sum(d==labels[i]["decision"] and r==labels[i]["rule_id"] for i,d,r in preds)/len(preds),4) if preds else 0,
 "limitations":"Synthetic rule-oracle labels are derived from the same documented policy logic. Metrics measure implementation consistency, not independent real-world model performance."}
 (ROOT/"reports").mkdir(exist_ok=True)
 (ROOT/"reports/dev_evaluation.json").write_text(json.dumps(out,indent=2))

 # Save reproducible evaluation charts as PNG files.
 graph_dir=ROOT/"reports"/"graphs"
 graph_dir.mkdir(parents=True,exist_ok=True)

 # 1. Decision accuracy compared with the majority-class baseline.
 fig,ax=plt.subplots(figsize=(7,5))
 names=["Policy engine","Majority baseline"]
 values=[out["decision_accuracy"],out["baseline_accuracy"]]
 bars=ax.bar(names,values)
 ax.set_ylim(0,1.05);ax.set_ylabel("Accuracy");ax.set_title("Development Accuracy vs Baseline")
 ax.bar_label(bars,labels=[f"{v:.1%}" for v in values],padding=3)
 fig.tight_layout();fig.savefig(graph_dir/"accuracy_vs_baseline.png",dpi=160);plt.close(fig)

 # 2. Confusion matrix (rows=actual, columns=predicted).
 matrix=[[sum(a==actual and b==pred for a,b in zip(y,yp)) for pred in classes] for actual in classes]
 fig,ax=plt.subplots(figsize=(7,6));im=ax.imshow(matrix,cmap="Blues")
 ax.set_xticks(range(len(classes)),classes,rotation=20,ha="right")
 ax.set_yticks(range(len(classes)),classes)
 ax.set_xlabel("Predicted decision");ax.set_ylabel("Actual decision");ax.set_title("Development Confusion Matrix")
 for i,row in enumerate(matrix):
  for j,value in enumerate(row): ax.text(j,i,str(value),ha="center",va="center",color="black")
 fig.colorbar(im,ax=ax,label="Claim count");fig.tight_layout()
 fig.savefig(graph_dir/"confusion_matrix.png",dpi=160);plt.close(fig)

 # 3. Per-class precision, recall and F1.
 metrics=["precision","recall","f1"]
 fig,ax=plt.subplots(figsize=(8,5));width=0.24
 for idx,metric in enumerate(metrics):
  vals=[per[cl][metric] for cl in classes]
  ax.bar([i+(idx-1)*width for i in range(len(classes))],vals,width,label=metric.capitalize())
 ax.set_xticks(range(len(classes)),classes);ax.set_ylim(0,1.05)
 ax.set_ylabel("Score");ax.set_title("Per-class Development Metrics");ax.legend()
 fig.tight_layout();fig.savefig(graph_dir/"per_class_metrics.png",dpi=160);plt.close(fig)

 # 4. Actual development label distribution.
 fig,ax=plt.subplots(figsize=(7,5));bars=ax.bar(classes,[counts[c] for c in classes])
 ax.set_ylabel("Number of claims");ax.set_title("Development Set Class Distribution")
 ax.bar_label(bars,padding=3);fig.tight_layout()
 fig.savefig(graph_dir/"class_distribution.png",dpi=160);plt.close(fig)

 print("Saved evaluation graphs to:",graph_dir)
 print(json.dumps(out,indent=2))
if __name__=="__main__":main()
