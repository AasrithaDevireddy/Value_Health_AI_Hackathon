import os, logging, csv
from dotenv import load_dotenv
load_dotenv()
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.models import ClaimInput, DecisionOutput
from app.policy import decide, retrieve_policy, POLICY
from app.db import init_db,is_duplicate,meal_total,save_claim_and_decision,list_claims,stats,query_plans,add_indexes,next_claim_id
from app.extraction import extract_file
from app.ai import retrieve_policy_semantic, assess_with_llm, ask_policy, llm_enabled

logging.basicConfig(level=logging.INFO); log=logging.getLogger('expense-checker')
ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title='Expense Claim Checker',version=os.getenv('APP_VERSION','1.0.0'),description='Synthetic-data reimbursement review prototype')
class PolicyQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=1000)

app.mount('/static',StaticFiles(directory=ROOT/'app'/'static'),name='static')
@app.on_event('startup')
def startup(): init_db()
@app.get('/',include_in_schema=False)
def home(): return FileResponse(ROOT/'app'/'static'/'index.html')
@app.get('/health')
def health(): return {'status':'ok','service':'expense-claim-checker'}
@app.get('/version')
def version(): return {'app_version':app.version,'model_version':'deterministic-policy-v1','commit_sha':os.getenv('GIT_COMMIT_SHA','local')}
@app.get('/policy')
def policy(): return {'rules':POLICY}
@app.post('/extract')
async def extract(file:UploadFile=File(...)):
    try: return extract_file(file.filename or '',await file.read())
    except Exception as e: log.warning('Receipt extraction failed: %s',e); raise HTTPException(422,str(e))
@app.post('/claims/decide',response_model=DecisionOutput)
def decide_claim(payload:ClaimInput):
    claim=payload.model_dump(mode='json'); dup=is_duplicate(claim)
    total=meal_total(claim['employee_id'],claim['expense_date'],claim['amount']) if claim['category']=='MEAL' and claim.get('amount') else None
    result=decide(claim,duplicate=dup,meal_day_total=total)
    try: save_claim_and_decision(claim,result)
    except Exception as e: log.exception('Persistence failed'); raise HTTPException(500,'Could not save claim decision')
    query=' '.join([claim.get('category',''),claim.get('trip_purpose') or '',result.reason])
    semantic=retrieve_policy_semantic(query,top_k=3)
    retrieved=[x['id'] for x in semantic]
    try:
        ai_assessment=assess_with_llm(claim,semantic,result.decision,result.reason)
    except Exception as e:
        log.exception('LLM assessment failed')
        ai_assessment={'enabled':True,'status':'error','message':str(e)[:300],'advisory_decision':None,'explanation':None,'cited_rules':[]}
    log.info('claim_decided',extra={'claim_id':claim['claim_id'],'decision':result.decision,'rule':result.rule_id})
    return DecisionOutput(claim_id=claim['claim_id'],decision=result.decision,rule_id=result.rule_id,reason=result.reason,confidence=result.confidence,extracted_fields={k:claim.get(k) for k in ['vendor','bill_number','amount','expense_date','category','gst_number']},retrieved_policy=retrieved,daily_meal_total=total,duplicate=dup,semantic_policy=semantic,ai_assessment=ai_assessment)
@app.get('/claims/next-id')
def get_next_claim_id():
    return {'claim_id': next_claim_id()}
@app.get('/claims')
def claims(limit:int=100):
    if limit<1 or limit>500: raise HTTPException(422,'limit must be between 1 and 500')
    return list_claims(limit)
@app.get('/dashboard/stats')
def dashboard_stats(): return stats()
@app.get('/database/query-plans')
def plans(): return query_plans()
@app.post('/database/indexes')
def indexes(): add_indexes(); return {'status':'indexes_created'}
@app.get('/sample-claims')
def sample_claims():
    path=ROOT/'data'/'claims_dev.csv'
    if not path.exists(): return []
    with path.open(encoding='utf-8') as f: return list(csv.DictReader(f))[:12]


@app.get('/ai/status')
def ai_status():
    sample=retrieve_policy_semantic("meal reimbursement daily cap",top_k=1)
    mode=sample[0].get('retrieval_mode','unknown') if sample else 'unavailable'
    return {'embedding_model':os.getenv('RAG_EMBEDDING_MODEL','sentence-transformers/all-MiniLM-L6-v2'),
            'retrieval_mode':mode,'llm_enabled':llm_enabled(),
            'llm_provider':'openrouter' if os.getenv('OPENROUTER_API_KEY') else ('openai' if os.getenv('OPENAI_API_KEY') else None),
            'llm_model':os.getenv('OPENROUTER_MODEL','openrouter/free') if os.getenv('OPENROUTER_API_KEY') else os.getenv('OPENAI_MODEL','gpt-4.1-mini')}

@app.post('/ai/ask')
def ai_ask(payload: PolicyQuestion):
    try: return ask_policy(payload.question)
    except Exception as e:
        log.exception('Policy assistant request failed')
        raise HTTPException(502,'Policy assistant provider request failed; check API key, model availability and quota.')
