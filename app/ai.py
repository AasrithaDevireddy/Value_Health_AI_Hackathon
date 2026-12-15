"""Semantic policy RAG and optional OpenAI-powered claim assessment.

RAG retrieves policy passages using sentence-transformer embeddings. The LLM
is advisory only: deterministic Python/SQL controls remain authoritative for
financial decisions and duplicate checks.
"""
from __future__ import annotations
import os
import re
from functools import lru_cache
from typing import Any

POLICY_CHUNKS = [
    {"id":"R1","title":"Meal reimbursement limit","text":"Meals are reimbursable up to INR 800 per employee per calendar day. The combined daily total across submitted meal claims must not exceed INR 800."},
    {"id":"R2","title":"Cab eligibility","text":"Cab fares are reimbursable only for trips after 21:00 or for documented airport transfers. Otherwise the claim is rejected."},
    {"id":"R3","title":"Hotel nightly limit and prior approval","text":"Hotel accommodation up to INR 4000 per night is reimbursable. A higher nightly rate requires documented prior approval before travel."},
    {"id":"R4","title":"Train business travel","text":"Train travel in standard or AC class is reimbursable for approved business travel. Missing travel purpose or receipt details require more information."},
    {"id":"R5","title":"Receipt evidence requirements","text":"Missing vendor, bill number, amount, expense date, or an unclear receipt total requires more information. Invalid or unreadable evidence must not be approved."},
    {"id":"R6","title":"Duplicate invoice prevention","text":"The same vendor, bill number, expense date and amount may be reimbursed only once. Duplicate claims are rejected."},
    {"id":"R7","title":"Business purpose","text":"Every expense must have a stated business trip purpose. A missing business purpose requires more information."},
    {"id":"R8","title":"Weekend manager note","text":"Weekend expenses on Saturday or Sunday require a manager note explaining business necessity. Missing notes require more information."},
    {"id":"R9","title":"International travel approval","text":"International business travel expenses require documented prior approval. Missing approval requires more information."},
]

_MODEL_NAME = os.getenv("RAG_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

@lru_cache(maxsize=1)
def _embedding_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(_MODEL_NAME)

@lru_cache(maxsize=1)
def _policy_vectors():
    import numpy as np
    model = _embedding_model()
    texts = [f"{x['title']}. {x['text']}" for x in POLICY_CHUNKS]
    vectors = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
    return np.asarray(vectors, dtype="float32")

def retrieve_policy_semantic(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Retrieve the most semantically relevant policy chunks by cosine similarity."""
    if not query or not query.strip():
        query = "expense reimbursement policy"
    try:
        import numpy as np
        model = _embedding_model()
        q = model.encode([query], normalize_embeddings=True, convert_to_numpy=True)[0]
        scores = _policy_vectors() @ q
        order = np.argsort(scores)[::-1][:max(1, min(top_k, len(POLICY_CHUNKS)))]
        return [
            {**POLICY_CHUNKS[int(i)], "similarity": round(float(scores[int(i)]), 4), "retrieval_mode":"sentence_transformer"}
            for i in order
        ]
    except Exception:
        # Keeps CI and offline demos operational. This is a lexical fallback,
        # not semantic vector retrieval; /ai/status exposes the active mode.
        import re
        terms=set(re.findall(r"[a-z0-9]+", query.lower()))
        ranked=[]
        for item in POLICY_CHUNKS:
            words=set(re.findall(r"[a-z0-9]+", (item["title"]+" "+item["text"]).lower()))
            score=len(terms & words)/(len(terms) or 1)
            ranked.append((score,item))
        ranked.sort(key=lambda x:(x[0],x[1]["id"]),reverse=True)
        return [{**item,"similarity":round(score,4),"retrieval_mode":"lexical_fallback"} for score,item in ranked[:max(1,min(top_k,len(ranked)))]]

def llm_enabled() -> bool:
    # OpenRouter provides access to free model routes; the OpenAI-compatible
    # client is configured with OpenRouter's base URL.
    return bool(os.getenv("OPENROUTER_API_KEY", "").strip() or os.getenv("OPENAI_API_KEY", "").strip())

def _llm_client():
    from openai import OpenAI
    if os.getenv("OPENROUTER_API_KEY", "").strip():
        return OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.environ["OPENROUTER_API_KEY"],
        )
    return OpenAI(api_key=os.environ["OPENAI_API_KEY"])

def _llm_model() -> str:
    if os.getenv("OPENROUTER_API_KEY", "").strip():
        return os.getenv("OPENROUTER_MODEL", "openrouter/free")
    return os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

def assess_with_llm(claim: dict, retrieved: list[dict], deterministic_decision: str, deterministic_reason: str) -> dict:
    """Ask an LLM for a grounded advisory assessment; never authorizes payment."""
    if not llm_enabled():
        return {
            "enabled": False,
            "status": "not_configured",
            "message": "Semantic RAG is available, but LLM assessment is disabled. Configure OPENROUTER_API_KEY (free route) or OPENAI_API_KEY to enable it.",
            "advisory_decision": None,
            "explanation": None,
            "cited_rules": [],
        }
    import json
    client = _llm_client()
    model = _llm_model()
    policy_context = "\n".join(
        f"{p['id']} — {p.get('title', p['id'])}: {p['text']}" for p in retrieved
    )
    safe_claim = {k: claim.get(k) for k in (
        "category", "vendor", "bill_number", "amount", "expense_date",
        "trip_purpose", "expense_time", "airport_trip", "prior_approval", "nights"
    )}
    prompt = f"""Assess this synthetic expense claim using ONLY the policy passages supplied.
Return valid JSON with keys advisory_decision (APPROVE, REJECT, NEEDS_INFO),
explanation (short), cited_rules (array of rule IDs), and missing_information (array).
Do not invent policy rules. If evidence is missing or ambiguous, use NEEDS_INFO.
This is advisory only; a deterministic rules engine makes the final decision.

POLICY PASSAGES:
{policy_context}

CLAIM:
{json.dumps(safe_claim, ensure_ascii=False)}

DETERMINISTIC ENGINE RESULT:
{deterministic_decision}: {deterministic_reason}
"""
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role":"system","content":"You are an expense-policy assistant. Ground every statement in the supplied policy. Never override the deterministic result or invent rules."},
            {"role":"user","content":prompt},
        ],
    )
    content = response.choices[0].message.content or "{}"
    try:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I)
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        parsed = json.loads(match.group(0) if match else cleaned)
    except Exception:
        parsed = {"explanation": content, "advisory_decision": None, "cited_rules": [], "missing_information": []}
    valid_rules = {x["id"] for x in retrieved}
    cited = [x for x in parsed.get("cited_rules", []) if x in valid_rules]
    advisory = parsed.get("advisory_decision")
    if advisory not in {"APPROVE","REJECT","NEEDS_INFO"}:
        advisory = None
    return {
        "enabled": True,
        "status": "completed",
        "model": model,
        "advisory_decision": advisory,
        "explanation": str(parsed.get("explanation", ""))[:1500],
        "cited_rules": cited,
        "missing_information": [str(x)[:200] for x in parsed.get("missing_information", [])[:10]],
        "final_decision_source": "deterministic_policy_engine",
    }

def ask_policy(question: str) -> dict:
    retrieved = retrieve_policy_semantic(question, top_k=3)
    if not llm_enabled():
        return {"answer":"Semantic retrieval found these relevant policy passages. Configure OPENROUTER_API_KEY or OPENAI_API_KEY to generate a grounded natural-language answer.","retrieved":retrieved,"llm_enabled":False}
    client=_llm_client()
    context="\\n".join(f"{p['id']}: {p['text']}" for p in retrieved)
    response=client.chat.completions.create(
        model=_llm_model(), temperature=0,
        messages=[
            {"role":"system","content":"Answer only from supplied policy passages. If they do not answer, say so. Cite rule IDs."},
            {"role":"user","content":f"Policy passages:\\n{context}\\n\\nQuestion: {question}"}
        ])
    return {"answer":response.choices[0].message.content or "", "retrieved":retrieved, "llm_enabled":True}
