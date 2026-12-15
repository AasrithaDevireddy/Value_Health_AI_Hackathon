"""Deterministic policy engine with transparent, auditable policy retrieval."""
from dataclasses import dataclass
import re
POLICY = {
 'R1':'Meals are reimbursable up to INR 800 per employee per calendar day. The combined daily total across submitted meal claims must not exceed INR 800.',
 'R2':'Cab fares are reimbursable only for trips after 21:00 or for documented airport transfers. Otherwise the claim is rejected.',
 'R3':'Hotel accommodation up to INR 4000 per night is reimbursable. A higher nightly rate requires documented prior approval before travel.',
 'R4':'Train travel in standard or AC class is reimbursable for approved business travel. Missing travel purpose or receipt details require more information.',
 'R5':'Missing vendor, bill number, amount, expense date, or an unclear receipt total requires more information. Invalid or unreadable evidence must not be approved.',
 'R6':'The same vendor, bill number, expense date and amount may be reimbursed only once. Duplicate claims are rejected.',
 'R7':'Every expense must have a stated business trip purpose. A missing business purpose requires more information.',
 'R8':'Weekend expenses (Saturday or Sunday) require a manager note explaining the business necessity. Missing notes require more information.',
 'R9':'International business travel expenses require documented prior approval. Missing approval requires more information.',
}
@dataclass
class Outcome:
 decision:str; rule_id:str; reason:str; confidence:float

def retrieve_policy(query:str, top_k:int=3)->list[str]:
    # Token overlap retrieval; no external model or invented rules. Deterministic and explainable.
    terms=set(re.findall(r'[a-z0-9]+',query.lower()))
    ranked=[]
    for rid,txt in POLICY.items():
        words=set(re.findall(r'[a-z0-9]+',txt.lower()))
        ranked.append((len(terms & words)/(len(terms) or 1),rid))
    ranked.sort(key=lambda x:(x[0],x[1]),reverse=True)
    return [rid for score,rid in ranked[:top_k] if score>0] or ['R5']

def decide(c:dict, duplicate=False, meal_day_total=None)->Outcome:
    required=['vendor','bill_number','amount','expense_date']
    missing=[k for k in required if c.get(k) in (None,'')]
    if missing: return Outcome('NEEDS_INFO','R5','Missing required receipt fields: '+', '.join(missing)+'.',.99)
    if c.get('unclear_total'): return Outcome('NEEDS_INFO','R5','Receipt total is unclear; request a legible itemised receipt.',.99)
    if not c.get('trip_purpose'): return Outcome('NEEDS_INFO','R7','Business trip purpose is missing.',.99)
    if duplicate: return Outcome('REJECT','R6','A matching vendor, bill number, date and amount already exists.',.99)
    try: amount=float(c['amount'])
    except (TypeError,ValueError): return Outcome('NEEDS_INFO','R5','Amount is not a valid number.',.99)
    if amount<=0: return Outcome('NEEDS_INFO','R5','Amount must be greater than zero.',.99)
    # Proposed kickoff extensions; confirm wording with organisers before representing them as official.
    try:
        is_weekend = __import__('datetime').date.fromisoformat(str(c.get('expense_date'))).weekday() >= 5
    except Exception:
        is_weekend = False
    if is_weekend and not c.get('manager_note'):
        return Outcome('NEEDS_INFO','R8','Weekend expense requires a manager note explaining business necessity.',.96)
    if str(c.get('trip_type','DOMESTIC')).upper() == 'INTERNATIONAL' and not c.get('prior_approval'):
        return Outcome('NEEDS_INFO','R9','International travel expense requires documented prior approval.',.96)
    cat=c.get('category')
    if cat=='MEAL':
        total=float(meal_day_total if meal_day_total is not None else amount)
        if total>800: return Outcome('REJECT','R1',f'Combined daily meal total is INR {total:.2f}, above the INR 800 cap.',.99)
        return Outcome('APPROVE','R1',f'Combined daily meal total is INR {total:.2f}, within the INR 800 cap.',.97)
    if cat=='CAB':
        tm=c.get('expense_time'); late=False
        if tm:
            try:
                hh,mm=map(int,tm.split(':')[:2]); late=(hh>21 or (hh==21 and mm>0))
            except Exception: return Outcome('NEEDS_INFO','R5','Cab time is invalid; provide a valid 24-hour time.',.8)
        if late or c.get('airport_trip'): return Outcome('APPROVE','R2','Cab is eligible because it was after 21:00 or marked as an airport transfer.',.96)
        if not tm: return Outcome('NEEDS_INFO','R2','Cab time is missing and airport transfer is not documented.',.95)
        return Outcome('REJECT','R2','Cab is neither after 21:00 nor an airport transfer.',.96)
    if cat=='HOTEL':
        nights=int(c.get('nights') or 1); nightly=amount/nights
        if nightly>4000 and not c.get('prior_approval'): return Outcome('NEEDS_INFO','R3',f'Nightly rate INR {nightly:.2f} exceeds INR 4,000; documented prior approval is required.',.97)
        return Outcome('APPROVE','R3',f'Nightly rate INR {nightly:.2f} is within the cap or prior approval is recorded.',.95)
    if cat=='TRAIN': return Outcome('APPROVE','R4','Train expense has required receipt fields and a stated business purpose.',.90)
    return Outcome('NEEDS_INFO','R5','Unsupported expense category.',.8)
