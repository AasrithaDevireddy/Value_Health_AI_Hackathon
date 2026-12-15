from app.policy import decide
BASE={'claim_id':'C-1','employee_id':'E-1','expense_date':'2026-12-01','category':'MEAL','vendor':'Cafe','bill_number':'INV-1','amount':500,'trip_purpose':'Client meeting'}
def test_meal_within_cap():assert decide(BASE,meal_day_total=500).decision=='APPROVE'
def test_meal_over_cap():assert decide(BASE,meal_day_total=900).decision=='REJECT'
def test_missing_vendor_needs_info():assert decide({**BASE,'vendor':None}).rule_id=='R5'
def test_missing_purpose_needs_info():assert decide({**BASE,'trip_purpose':None}).rule_id=='R7'
def test_duplicate_rejected():assert decide(BASE,duplicate=True).rule_id=='R6'
def test_cab_before_9_rejected():assert decide({**BASE,'category':'CAB','expense_time':'20:59'}).decision=='REJECT'
def test_cab_at_9_exactly_is_not_after_9():assert decide({**BASE,'category':'CAB','expense_time':'21:00'}).decision=='REJECT'
def test_cab_after_9_approved():assert decide({**BASE,'category':'CAB','expense_time':'21:01'}).decision=='APPROVE'
def test_cab_early_morning_not_automatically_approved():assert decide({**BASE,'category':'CAB','expense_time':'04:30'}).decision=='REJECT'
def test_cab_missing_time_needs_info():assert decide({**BASE,'category':'CAB','expense_time':None}).decision=='NEEDS_INFO'
def test_airport_cab_approved():assert decide({**BASE,'category':'CAB','airport_trip':True}).decision=='APPROVE'
def test_hotel_approval():assert decide({**BASE,'category':'HOTEL','amount':10000,'nights':2,'prior_approval':False}).decision=='NEEDS_INFO'
def test_hotel_with_approval():assert decide({**BASE,'category':'HOTEL','amount':10000,'nights':2,'prior_approval':True}).decision=='APPROVE'
def test_unclear_total():assert decide({**BASE,'unclear_total':True}).decision=='NEEDS_INFO'

def test_weekend_requires_manager_note():
    assert decide({**BASE,'expense_date':'2026-12-19'}).rule_id=='R8'
def test_weekend_with_manager_note_continues_to_category_rule():
    assert decide({**BASE,'expense_date':'2026-12-19','manager_note':'Emergency client support'}).rule_id=='R1'
def test_international_requires_prior_approval():
    assert decide({**BASE,'trip_type':'INTERNATIONAL','prior_approval':False}).rule_id=='R9'
