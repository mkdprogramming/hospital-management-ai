import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path):
    # Must be set BEFORE any request (app reads DB_PATH per request).
    os.environ["DB_PATH"] = str(tmp_path / "test.db")
    from src.main import app
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_root(client):
    assert client.get("/").status_code == 200


def test_create_and_get_patient(client):
    r = client.post("/patients", json={
        "name": "Test Patient", "age": 30, "gender": "female",
        "phone": "+8801700000000", "blood_group": "AB+"})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert r.json()["name"] == "Test Patient"
    r = client.get(f"/patients/{pid}")
    assert r.status_code == 200
    assert r.json()["blood_group"] == "AB+"
    assert client.get("/patients/99999").status_code == 404


def test_doctors_list_non_empty(client):
    r = client.get("/doctors")
    assert r.status_code == 200
    assert len(r.json()) >= 3
    assert any(d["name"] == "Dr. Ayesha Rahman" for d in r.json())


def test_create_appointment(client):
    patients = client.get("/patients").json()
    doctors = client.get("/doctors").json()
    r = client.post("/appointments", json={
        "patient_id": patients[0]["id"], "doctor_id": doctors[0]["id"],
        "date": "2026-12-10", "reason": "Checkup"})
    assert r.status_code == 201
    assert r.json()["patient_id"] == patients[0]["id"]
    assert len(client.get("/appointments").json()) >= 1
    # Invalid patient/doctor are rejected.
    assert client.post("/appointments", json={
        "patient_id": 99999, "doctor_id": doctors[0]["id"],
        "date": "2026-12-10", "reason": "x"}).status_code == 404


def test_triage_chest_pain_critical_or_high(client):
    r = client.post("/triage", json={
        "age": 60, "symptoms": ["fever"], "temperature_c": 39.5,
        "has_chest_pain": True, "has_breathlessness": True})
    assert r.status_code == 200
    assert r.json()["priority"] in ("critical", "high")
    assert r.json()["score"] >= 45
    assert "disclaimer" in r.json()


def test_triage_mild_low_or_medium(client):
    r = client.post("/triage", json={
        "age": 30, "symptoms": ["cough"], "temperature_c": 37.0,
        "has_chest_pain": False, "has_breathlessness": False})
    assert r.status_code == 200
    assert r.json()["priority"] in ("low", "medium")
    assert r.json()["score"] < 45


def test_beds_summary_and_admit_discharge(client):
    r = client.get("/beds")
    assert r.status_code == 200
    assert r.json()["summary"]["total"] == 10
    before = r.json()["summary"]["available"]
    assert before == 7  # 3 of 10 seeded occupied
    free_bed = next(b for b in r.json()["beds"] if not b["occupied"])
    patient_id = client.get("/patients").json()[0]["id"]
    r = client.post(f"/beds/{free_bed['id']}/admit",
                    json={"patient_id": patient_id})
    assert r.status_code == 200
    assert r.json()["occupied"] == 1
    assert client.get("/beds").json()["summary"]["available"] == before - 1
    r = client.post(f"/beds/{free_bed['id']}/discharge")
    assert r.status_code == 200
    assert r.json()["occupied"] == 0
    assert client.get("/beds").json()["summary"]["available"] == before
