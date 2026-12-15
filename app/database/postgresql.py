import json
import re
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .base import DatabaseBackend


class PostgreSQLBackend(DatabaseBackend):
    def __init__(self, database_url):
        self.database_url = database_url

    @contextmanager
    def connection(self):
        conn = psycopg.connect(self.database_url, row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self):
        schema = Path(__file__).with_name("schema_postgresql.sql").read_text(encoding="utf-8")
        with self.connection() as conn:
            conn.execute(schema)
            conn.execute("ALTER TABLE claims ADD COLUMN IF NOT EXISTS raw_extracted_data JSONB")
            conn.execute("ALTER TABLE claims_history ADD COLUMN IF NOT EXISTS raw_extracted_data JSONB")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id,expense_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id,created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_employee_date ON claims_history(employee_id,expense_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_duplicate ON claims(lower(vendor),bill_number,expense_date,amount)")
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate_bill ON claims_history(lower(vendor),bill_number,expense_date,amount)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)")

    def add_indexes(self):
        with self.connection() as conn:
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_employee_date ON claims_history(employee_id,expense_date)")
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate_bill ON claims_history(lower(vendor),bill_number,expense_date,amount)")

    def is_duplicate(self, claim):
        if not claim.get("vendor") or not claim.get("bill_number") or claim.get("amount") is None:
            return False
        with self.connection() as conn:
            conn.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (f"{str(claim.get('vendor')).lower()}|{claim.get('bill_number')}|{claim.get('expense_date')}|{claim.get('amount')}",),
            )
            row = conn.execute(
                """SELECT 1 FROM claims_history
                   WHERE lower(vendor)=lower(%s) AND bill_number=%s AND expense_date=%s AND amount=%s LIMIT 1""",
                (claim.get("vendor"), claim.get("bill_number"), str(claim.get("expense_date")), claim.get("amount")),
            ).fetchone()
            if row:
                return True
            row = conn.execute(
                """SELECT 1 FROM claims
                   WHERE lower(vendor)=lower(%s) AND bill_number=%s AND expense_date=%s AND amount=%s LIMIT 1""",
                (claim.get("vendor"), claim.get("bill_number"), str(claim.get("expense_date")), claim.get("amount")),
            ).fetchone()
            return bool(row)

    def meal_total(self, employee_id, expense_date, amount):
        with self.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{employee_id}|{expense_date}",))
            row = conn.execute(
                """SELECT COALESCE(SUM(amount),0) AS total FROM claims
                   WHERE employee_id=%s AND expense_date=%s AND category='MEAL'""",
                (employee_id, str(expense_date)),
            ).fetchone()
            return float(row["total"] or 0) + float(amount)

    def save_claim_and_decision(self, claim, result):
        duplicate_key = f"{str(claim.get('vendor') or '').lower()}|{claim.get('bill_number')}|{claim.get('expense_date')}|{claim.get('amount')}"
        meal_key = f"{claim.get('employee_id')}|{claim.get('expense_date')}"
        with self.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (duplicate_key,))
            if claim.get("category") == "MEAL":
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (meal_key,))

            conn.execute(
                """INSERT INTO claims
                   (claim_id,employee_id,expense_date,category,vendor,bill_number,amount,gst_number,trip_purpose,payload_json,raw_extracted_data)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb)
                   ON CONFLICT(claim_id) DO UPDATE SET
                   employee_id=EXCLUDED.employee_id,expense_date=EXCLUDED.expense_date,category=EXCLUDED.category,
                   vendor=EXCLUDED.vendor,bill_number=EXCLUDED.bill_number,amount=EXCLUDED.amount,gst_number=EXCLUDED.gst_number,
                   trip_purpose=EXCLUDED.trip_purpose,payload_json=EXCLUDED.payload_json,raw_extracted_data=EXCLUDED.raw_extracted_data""",
                (
                    claim["claim_id"], claim["employee_id"], str(claim["expense_date"]), claim["category"],
                    claim.get("vendor"), claim.get("bill_number"), claim.get("amount"), claim.get("gst_number"),
                    claim.get("trip_purpose"), json.dumps(claim, default=str),
                    json.dumps(claim.get("raw_extracted_data")) if claim.get("raw_extracted_data") is not None else None,
                ),
            )
            conn.execute(
                "INSERT INTO decisions(claim_id,decision,rule_id,reason,confidence) VALUES(%s,%s,%s,%s,%s)",
                (claim["claim_id"], result.decision, result.rule_id, result.reason, result.confidence),
            )
            conn.execute(
                "INSERT INTO audit_log(claim_id,event,details_json) VALUES(%s,%s,%s::jsonb)",
                (claim["claim_id"], "DECISION_CREATED", json.dumps({
                    "decision": result.decision, "rule_id": result.rule_id, "reason": result.reason
                })),
            )

    def next_claim_id(self):
        with self.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('next_claim_id'))")
            row = conn.execute(
                """SELECT COALESCE(MAX(
                       CASE WHEN claim_id ~ '^CLM-[0-9]+$'
                            THEN substring(claim_id from '([0-9]+)$')::bigint END),0) AS highest
                   FROM claims"""
            ).fetchone()
            highest = int(row["highest"] or 0)
            return f"CLM-{highest + 1:06d}"

    def list_claims(self, limit=100):
        with self.connection() as conn:
            rows = conn.execute(
                """SELECT c.*,d.decision,d.rule_id,d.reason,d.created_at AS decision_at
                   FROM claims c LEFT JOIN LATERAL (
                       SELECT * FROM decisions WHERE claim_id=c.claim_id ORDER BY id DESC LIMIT 1
                   ) d ON TRUE
                   ORDER BY c.created_at DESC LIMIT %s""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def stats(self):
        with self.connection() as conn:
            total = conn.execute("SELECT COUNT(*) AS n FROM claims").fetchone()["n"]
            history = conn.execute("SELECT COUNT(*) AS n FROM claims_history").fetchone()["n"]
            rows = conn.execute(
                """SELECT d.decision,COUNT(*) AS n FROM (
                       SELECT DISTINCT ON (claim_id) claim_id,decision,id
                       FROM decisions ORDER BY claim_id,id DESC
                   ) d GROUP BY d.decision"""
            ).fetchall()
            by = {row["decision"]: row["n"] for row in rows}
            return {"total_claims": total, "history_records": history, "decisions": by}

    def query_plans(self):
        with self.connection() as conn:
            employee = conn.execute(
                """EXPLAIN (FORMAT JSON)
                   SELECT * FROM claims_history
                   WHERE employee_id=%s AND expense_date BETWEEN %s AND %s""",
                ("E001", "2026-01-01", "2026-12-31"),
            ).fetchone()
            duplicate = conn.execute(
                """EXPLAIN (FORMAT JSON)
                   SELECT 1 FROM claims_history
                   WHERE lower(vendor)=lower(%s) AND bill_number=%s AND expense_date=%s AND amount=%s LIMIT 1""",
                ("Cafe", "X", "2026-01-01", 100),
            ).fetchone()
            key = next(iter(employee))
            duplicate_key = next(iter(duplicate))
            return {
                "database": "postgresql",
                "employee_date": employee[key],
                "duplicate": duplicate[duplicate_key],
            }
