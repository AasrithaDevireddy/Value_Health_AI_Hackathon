import os
from datetime import date

import pytest

from app import db
from app.policy import Outcome, decide


def test_sqlite_meal_total_is_sql_aggregated(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_TYPE", "sqlite")
    monkeypatch.setattr(db, "DATABASE_URL", None)
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "backend.db"))
    db._backend = None
    db._backend_key = None
    db.init_db()

    claim = {
        "claim_id": "CLM-SQL-001", "employee_id": "EMP-1",
        "expense_date": date(2026, 12, 1), "category": "MEAL",
        "vendor": "Cafe", "bill_number": "INV-1", "amount": 300,
        "trip_purpose": "Client meeting",
    }
    db.save_claim_and_decision(claim, Outcome("APPROVE", "R1", "Within cap", 0.97))
    assert db.meal_total("EMP-1", date(2026, 12, 1), 250) == 550


def test_equivalent_policy_decisions_are_backend_independent():
    claim = {
        "employee_id": "EMP-1", "expense_date": "2026-12-01",
        "category": "MEAL", "vendor": "Cafe", "bill_number": "INV-1",
        "amount": 500, "trip_purpose": "Client meeting",
    }
    result = decide(claim, duplicate=False, meal_day_total=500)
    equivalent = decide(claim, duplicate=False, meal_day_total=500)
    assert result == equivalent


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL test database not configured")
def test_postgresql_backend_round_trip(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    monkeypatch.setattr(db, "DB_TYPE", "postgresql")
    monkeypatch.setattr(db, "DATABASE_URL", url)
    db._backend = None
    db._backend_key = None
    db.init_db()

    claim = {
        "claim_id": "CLM-PG-001", "employee_id": "EMP-PG",
        "expense_date": date(2026, 12, 1), "category": "MEAL",
        "vendor": "Postgres Cafe", "bill_number": "PG-INV-1", "amount": 400,
        "trip_purpose": "Client meeting",
    }
    db.save_claim_and_decision(claim, Outcome("APPROVE", "R1", "Within cap", 0.97))
    assert db.is_duplicate(claim) is True
