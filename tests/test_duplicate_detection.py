from datetime import date
from app import db
from app.policy import Outcome

def test_duplicate_detected_even_if_same_claim_id_is_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "claims.db"))
    db.init_db()
    claim = {
        "claim_id": "CLM-DUP-001",
        "employee_id": "EMP-001",
        "expense_date": date(2026, 2, 17),
        "category": "MEAL",
        "vendor": "Cedar Residency",
        "bill_number": "INV-000001",
        "amount": 323.26,
        "gst_number": "29ABCDE1234F1Z5",
        "trip_purpose": "Client meeting",
    }
    assert db.is_duplicate(claim) is False
    db.save_claim_and_decision(
        claim, Outcome("APPROVE", "R1", "Within meal cap", 0.97)
    )
    # The same receipt is a duplicate even if a client accidentally reuses its claim ID.
    assert db.is_duplicate(claim) is True

def test_duplicate_detected_case_insensitively(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "claims.db"))
    db.init_db()
    original = {
        "claim_id": "CLM-DUP-002", "employee_id": "EMP-002",
        "expense_date": date(2026, 2, 18), "category": "MEAL",
        "vendor": "Cedar Residency", "bill_number": "INV-000002",
        "amount": 400.0, "gst_number": None, "trip_purpose": "Meeting",
    }
    db.save_claim_and_decision(original, Outcome("APPROVE", "R1", "Within cap", 0.97))
    repeated = {**original, "claim_id": "CLM-DUP-003", "vendor": "CEDAR RESIDENCY"}
    assert db.is_duplicate(repeated) is True
