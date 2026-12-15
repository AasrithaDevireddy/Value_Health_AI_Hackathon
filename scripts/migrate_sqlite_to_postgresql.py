import argparse
import json
import sqlite3
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


def main():
    parser = argparse.ArgumentParser(description="Migrate ClaimWise SQLite data into PostgreSQL")
    parser.add_argument("--sqlite-path", default=str(Path(__file__).resolve().parents[1] / "runtime" / "expense_checker.db"))
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--truncate", action="store_true", help="Clear target tables before migration")
    args = parser.parse_args()

    sqlite = sqlite3.connect(args.sqlite_path)
    sqlite.row_factory = sqlite3.Row

    with psycopg.connect(args.database_url, row_factory=dict_row) as pg:
        schema_path = Path(__file__).resolve().parents[1] / "app" / "database" / "schema_postgresql.sql"
        pg.execute(schema_path.read_text(encoding="utf-8"))
        pg.execute("ALTER TABLE claims ADD COLUMN IF NOT EXISTS raw_extracted_data JSONB")
        pg.execute("ALTER TABLE claims_history ADD COLUMN IF NOT EXISTS raw_extracted_data JSONB")
        if args.truncate:
            pg.execute("TRUNCATE TABLE audit_log, decisions, claims, claims_history")

        claims = sqlite.execute("SELECT * FROM claims").fetchall()
        for row in claims:
            payload = row["payload_json"]
            raw = row["raw_extracted_data"] if "raw_extracted_data" in row.keys() else None
            pg.execute(
                """INSERT INTO claims
                   (claim_id,employee_id,expense_date,category,vendor,bill_number,amount,gst_number,trip_purpose,payload_json,raw_extracted_data,created_at)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s)
                   ON CONFLICT(claim_id) DO UPDATE SET employee_id=EXCLUDED.employee_id,expense_date=EXCLUDED.expense_date,
                   category=EXCLUDED.category,vendor=EXCLUDED.vendor,bill_number=EXCLUDED.bill_number,amount=EXCLUDED.amount,
                   gst_number=EXCLUDED.gst_number,trip_purpose=EXCLUDED.trip_purpose,payload_json=EXCLUDED.payload_json,
                   raw_extracted_data=EXCLUDED.raw_extracted_data,created_at=EXCLUDED.created_at""",
                (
                    row["claim_id"], row["employee_id"], row["expense_date"], row["category"],
                    row["vendor"], row["bill_number"], row["amount"], row["gst_number"],
                    row["trip_purpose"], payload, raw, row["created_at"],
                ),
            )

        decisions = sqlite.execute("SELECT * FROM decisions").fetchall()
        for row in decisions:
            pg.execute(
                """INSERT INTO decisions(id,claim_id,decision,rule_id,reason,confidence,created_at)
                   VALUES(%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT(id) DO UPDATE SET claim_id=EXCLUDED.claim_id,decision=EXCLUDED.decision,
                   rule_id=EXCLUDED.rule_id,reason=EXCLUDED.reason,confidence=EXCLUDED.confidence,created_at=EXCLUDED.created_at""",
                (row["id"], row["claim_id"], row["decision"], row["rule_id"], row["reason"], row["confidence"], row["created_at"]),
            )

        audits = sqlite.execute("SELECT * FROM audit_log").fetchall()
        for row in audits:
            pg.execute(
                """INSERT INTO audit_log(id,claim_id,event,details_json,created_at)
                   VALUES(%s,%s,%s,%s::jsonb,%s)
                   ON CONFLICT(id) DO UPDATE SET claim_id=EXCLUDED.claim_id,event=EXCLUDED.event,
                   details_json=EXCLUDED.details_json,created_at=EXCLUDED.created_at""",
                (row["id"], row["claim_id"], row["event"], row["details_json"], row["created_at"]),
            )

        history = sqlite.execute("SELECT * FROM claims_history").fetchall()
        for row in history:
            pg.execute(
                """INSERT INTO claims_history(id,employee_id,expense_date,vendor,bill_number,amount,category,raw_extracted_data)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
                   ON CONFLICT(id) DO UPDATE SET employee_id=EXCLUDED.employee_id,expense_date=EXCLUDED.expense_date,
                   vendor=EXCLUDED.vendor,bill_number=EXCLUDED.bill_number,amount=EXCLUDED.amount,
                   category=EXCLUDED.category,raw_extracted_data=EXCLUDED.raw_extracted_data""",
                (
                    row["id"], row["employee_id"], row["expense_date"], row["vendor"],
                    row["bill_number"], row["amount"], row["category"],
                    row["raw_extracted_data"] if "raw_extracted_data" in row.keys() else None,
                ),
            )

        pg.execute("SELECT setval(pg_get_serial_sequence('decisions','id'), GREATEST(COALESCE((SELECT MAX(id) FROM decisions),0),1), true)")
        pg.execute("SELECT setval(pg_get_serial_sequence('audit_log','id'), GREATEST(COALESCE((SELECT MAX(id) FROM audit_log),0),1), true)")

    sqlite.close()
    print("SQLite data migrated to PostgreSQL.")
