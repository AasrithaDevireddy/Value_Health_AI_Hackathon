from app import db

def test_claim_ids_are_sequential_and_zero_padded(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "sequence.db"))
    db.init_db()
    assert db.next_claim_id() == "CLM-000001"
    with db.connection() as conn:
        conn.execute(
            "INSERT INTO claims (claim_id,employee_id,expense_date,category,payload_json) VALUES (?,?,?,?,?)",
            ("CLM-000001", "EMP-001", "2026-02-17", "MEAL", "{}"),
        )
    assert db.next_claim_id() == "CLM-000002"
    with db.connection() as conn:
        conn.execute(
            "INSERT INTO claims (claim_id,employee_id,expense_date,category,payload_json) VALUES (?,?,?,?,?)",
            ("CLM-000009", "EMP-001", "2026-02-17", "MEAL", "{}"),
        )
    assert db.next_claim_id() == "CLM-000010"
