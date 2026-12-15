import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .base import DatabaseBackend


class SQLiteBackend(DatabaseBackend):
    def __init__(self, db_path):
        self.db_path = db_path

    @contextmanager
    def connection(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self):
        schema = Path(__file__).with_name("schema_sqlite.sql").read_text(encoding="utf-8")
        with self.connection() as conn:
            conn.executescript(schema)
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(claims)").fetchall()}
            if "raw_extracted_data" not in columns:
                conn.execute("ALTER TABLE claims ADD COLUMN raw_extracted_data TEXT")
            history_columns = {row["name"] for row in conn.execute("PRAGMA table_info(claims_history)").fetchall()}
            if "raw_extracted_data" not in history_columns:
                conn.execute("ALTER TABLE claims_history ADD COLUMN raw_extracted_data TEXT")
            self.add_indexes(conn)

    def add_indexes(self, conn=None):
        def apply(connection):
            connection.execute("CREATE INDEX IF NOT EXISTS idx_claims_employee_date ON claims(employee_id,expense_date)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_decisions_claim ON decisions(claim_id,created_at)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_history_employee_date ON claims_history(employee_id,expense_date)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)")
            connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_history_duplicate_bill ON claims_history(lower(vendor),bill_number,expense_date,amount)")
        if conn is not None:
            apply(conn)
        else:
            with self.connection() as connection:
                apply(connection)

    def is_duplicate(self, claim):
        vendor = claim.get("vendor")
        bill_number = claim.get("bill_number")
        expense_date = str(claim.get("expense_date"))
        amount = claim.get("amount")
        with self.connection() as conn:
            query = "SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1"
            if conn.execute(query, (vendor, bill_number, expense_date, amount)).fetchone():
                return True
            query = "SELECT 1 FROM claims WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1"
            return bool(conn.execute(query, (vendor, bill_number, expense_date, amount)).fetchone())

    def meal_total(self, employee_id, expense_date, amount):
        with self.connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(amount),0) total FROM claims WHERE employee_id=? AND expense_date=? AND category='MEAL'",
                (employee_id, str(expense_date)),
            ).fetchone()
            return float(row["total"] or 0) + float(amount)

    def save_claim_and_decision(self, claim, result):
        with self.connection() as conn:
            conn.execute(
                """INSERT INTO claims
                   (claim_id,employee_id,expense_date,category,vendor,bill_number,amount,gst_number,trip_purpose,payload_json,raw_extracted_data)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(claim_id) DO UPDATE SET
                   employee_id=excluded.employee_id,expense_date=excluded.expense_date,category=excluded.category,
                   vendor=excluded.vendor,bill_number=excluded.bill_number,amount=excluded.amount,gst_number=excluded.gst_number,
                   trip_purpose=excluded.trip_purpose,payload_json=excluded.payload_json,raw_extracted_data=excluded.raw_extracted_data""",
                (
                    claim["claim_id"], claim["employee_id"], str(claim["expense_date"]), claim["category"],
                    claim.get("vendor"), claim.get("bill_number"), claim.get("amount"), claim.get("gst_number"),
                    claim.get("trip_purpose"), json.dumps(claim, default=str),
                    json.dumps(claim.get("raw_extracted_data"), default=str) if claim.get("raw_extracted_data") is not None else None,
                ),
            )
            conn.execute(
                "INSERT INTO decisions(claim_id,decision,rule_id,reason,confidence) VALUES(?,?,?,?,?)",
                (claim["claim_id"], result.decision, result.rule_id, result.reason, result.confidence),
            )
            conn.execute(
                "INSERT INTO audit_log(claim_id,event,details_json) VALUES(?,?,?)",
                (claim["claim_id"], "DECISION_CREATED", json.dumps({
                    "decision": result.decision, "rule_id": result.rule_id, "reason": result.reason
                })),
            )

    def next_claim_id(self):
        with self.connection() as conn:
            rows = conn.execute("SELECT claim_id FROM claims WHERE claim_id GLOB 'CLM-[0-9]*'").fetchall()
        highest = 0
        for row in rows:
            match = re.fullmatch(r"CLM-(\d+)", row["claim_id"] or "")
            if match:
                highest = max(highest, int(match.group(1)))
        return f"CLM-{highest + 1:06d}"

    def list_claims(self, limit=100):
        with self.connection() as conn:
            rows = conn.execute(
                """SELECT c.*,d.decision,d.rule_id,d.reason,d.created_at decision_at
                   FROM claims c LEFT JOIN decisions d ON d.id=(SELECT MAX(id) FROM decisions WHERE claim_id=c.claim_id)
                   ORDER BY c.created_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def stats(self):
        with self.connection() as conn:
            total = conn.execute("SELECT COUNT(*) n FROM claims").fetchone()["n"]
            by = {row["decision"]: row["n"] for row in conn.execute(
                """SELECT d.decision,COUNT(*) n FROM
                   (SELECT claim_id,MAX(id) mid FROM decisions GROUP BY claim_id) x
                   JOIN decisions d ON d.id=x.mid GROUP BY d.decision"""
            )}
            history = conn.execute("SELECT COUNT(*) n FROM claims_history").fetchone()["n"]
            return {"total_claims": total, "history_records": history, "decisions": by}

    def query_plans(self):
        with self.connection() as conn:
            q1_before = conn.execute(
                """EXPLAIN QUERY PLAN SELECT * FROM claims_history
                   WHERE employee_id=? AND expense_date BETWEEN ? AND ?""",
                ("E001", "2026-01-01", "2026-12-31"),
            ).fetchall()
            q2_before = conn.execute(
                """EXPLAIN QUERY PLAN SELECT 1 FROM claims_history
                   WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1""",
                ("Cafe", "X", "2026-01-01", 100),
            ).fetchall()
        return {
            "database": "sqlite",
            "employee_date": [dict(row) for row in q1_before],
            "duplicate": [dict(row) for row in q2_before],
        }
