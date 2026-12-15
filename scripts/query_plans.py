import argparse
import sqlite3
from pathlib import Path

import psycopg


def sqlite_plans(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("DROP INDEX IF EXISTS idx_history_employee_date")
    conn.execute("DROP INDEX IF EXISTS idx_history_duplicate")
    before_employee = [dict(r) for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM claims_history WHERE employee_id=? AND expense_date BETWEEN ? AND ?",
        ("E001", "2026-01-01", "2026-12-31"),
    ).fetchall()]
    before_duplicate = [dict(r) for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1",
        ("Cafe", "X", "2026-01-01", 100),
    ).fetchall()]
    conn.execute("CREATE INDEX idx_history_employee_date ON claims_history(employee_id,expense_date)")
    conn.execute("CREATE INDEX idx_history_duplicate ON claims_history(lower(vendor),bill_number,expense_date,amount)")
    after_employee = [dict(r) for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM claims_history WHERE employee_id=? AND expense_date BETWEEN ? AND ?",
        ("E001", "2026-01-01", "2026-12-31"),
    ).fetchall()]
    after_duplicate = [dict(r) for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT 1 FROM claims_history WHERE lower(vendor)=lower(?) AND bill_number=? AND expense_date=? AND amount=? LIMIT 1",
        ("Cafe", "X", "2026-01-01", 100),
    ).fetchall()]
    conn.commit()
    conn.close()
    return {
        "before": {"employee_date": before_employee, "duplicate": before_duplicate},
        "after": {"employee_date": after_employee, "duplicate": after_duplicate},
    }


def postgres_plans(database_url):
    with psycopg.connect(database_url) as conn:
        conn.execute("DROP INDEX IF EXISTS idx_history_employee_date")
        before_employee = conn.execute(
            "EXPLAIN (FORMAT JSON, COSTS TRUE) SELECT * FROM claims_history WHERE employee_id=%s AND expense_date BETWEEN %s AND %s",
            ("E001", "2026-01-01", "2026-12-31"),
        ).fetchone()[0]
        conn.execute("CREATE INDEX idx_history_employee_date ON claims_history(employee_id,expense_date)")
        after_employee = conn.execute(
            "EXPLAIN (FORMAT JSON, COSTS TRUE) SELECT * FROM claims_history WHERE employee_id=%s AND expense_date BETWEEN %s AND %s",
            ("E001", "2026-01-01", "2026-12-31"),
        ).fetchone()[0]
        return {
            "before": {"employee_date": before_employee},
            "after": {"employee_date": after_employee},
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-type", choices=["sqlite", "postgresql"], default="sqlite")
    parser.add_argument("--sqlite-path", default=str(Path(__file__).resolve().parents[1] / "runtime" / "expense_checker.db"))
    parser.add_argument("--database-url")
    args = parser.parse_args()
    if args.db_type == "sqlite":
        print(sqlite_plans(args.sqlite_path))
    else:
        if not args.database_url:
            raise SystemExit("--database-url is required")
        print(postgres_plans(args.database_url))


if __name__ == "__main__":
    main()
