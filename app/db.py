import os
from pathlib import Path

from app.database import get_database


DB_TYPE = os.getenv("DB_TYPE", "sqlite")
SQLITE_PATH = os.getenv(
    "SQLITE_PATH",
    str(Path(__file__).resolve().parents[1] / "runtime" / "expense_checker.db"),
)
DATABASE_URL = os.getenv("DATABASE_URL")
DB_PATH = SQLITE_PATH

_backend = None
_backend_key = None


def _get_backend():
    global _backend, _backend_key
    key = (DB_TYPE, DATABASE_URL, DB_PATH)
    if _backend is None or _backend_key != key:
        _backend = get_database(
            db_type=DB_TYPE,
            database_url=DATABASE_URL,
            sqlite_path=DB_PATH,
        )
        _backend_key = key
    return _backend


def get_backend():
    return _get_backend()


def init_db():
    return _get_backend().init_db()


def connection():
    return _get_backend().connection()


def is_duplicate(claim):
    return _get_backend().is_duplicate(claim)


def meal_total(employee_id, expense_date, amount):
    return _get_backend().meal_total(employee_id, expense_date, amount)


def save_claim_and_decision(claim, result):
    return _get_backend().save_claim_and_decision(claim, result)


def next_claim_id():
    return _get_backend().next_claim_id()


def list_claims(limit=100):
    return _get_backend().list_claims(limit)


def stats():
    return _get_backend().stats()


def query_plans():
    return _get_backend().query_plans()


def add_indexes():
    return _get_backend().add_indexes()
