from datetime import date, time
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict, field_validator

Category = Literal['MEAL','CAB','HOTEL','TRAIN']
class ClaimInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    claim_id: str = Field(min_length=3, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    employee_id: str = Field(min_length=2, max_length=64)
    employee_grade: str = Field(default='G1', min_length=1, max_length=20)
    trip_purpose: Optional[str] = Field(default=None, max_length=300)
    expense_date: date
    category: Category
    vendor: Optional[str] = Field(default=None, max_length=120)
    bill_number: Optional[str] = Field(default=None, max_length=80)
    amount: Optional[float] = Field(default=None, gt=0, le=1_000_000)
    gst_number: Optional[str] = Field(default=None, max_length=20)
    trip_type: str = Field(default='DOMESTIC', max_length=30)
    trip_id: Optional[str] = Field(default=None, max_length=64)
    prior_approval: bool = False
    airport_trip: bool = False
    expense_time: Optional[str] = None
    manager_note: Optional[str] = Field(default=None, max_length=500)
    nights: int = Field(default=1, ge=1, le=90)
    unclear_total: bool = False

    @field_validator('expense_time')
    @classmethod
    def valid_time(cls, v):
        if v in (None, ''): return None
        try: time.fromisoformat(v)
        except ValueError: raise ValueError('expense_time must use HH:MM or HH:MM:SS')
        return v[:5]

    @field_validator('vendor','bill_number','gst_number','trip_purpose','manager_note')
    @classmethod
    def empty_to_none(cls, v):
        return v or None

class DecisionOutput(BaseModel):
    claim_id: str
    decision: Literal['APPROVE','REJECT','NEEDS_INFO']
    rule_id: str
    reason: str
    confidence: float
    extracted_fields: dict
    retrieved_policy: list[str]
    daily_meal_total: Optional[float] = None
    duplicate: bool = False
    semantic_policy: list[dict] = Field(default_factory=list)
    ai_assessment: Optional[dict] = None

