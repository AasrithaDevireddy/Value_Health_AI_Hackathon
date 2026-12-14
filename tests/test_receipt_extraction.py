from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

def test_receipt_extraction_populates_all_expected_fields():
    fixture = Path(__file__).parent / "fixtures" / "cedar_residency.png"
    with TestClient(app) as client:
        response = client.post(
            "/extract",
            files={"file": ("cedar-residency.png", fixture.read_bytes(), "image/png")},
        )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["vendor"] == "Cedar Residency"
    assert data["bill_number"] == "INV-000001"
    assert data["expense_date"] == "2026-02-17"
    assert data["category"] == "MEAL"
    assert data["amount"] == 323.26
    assert data["gst_number"] == "29ABCDE1234F1Z5"
    assert data["unclear_total"] is False
