"""Hospital Management AI — FastAPI + SQLite (stdlib sqlite3).
DB path is read from DB_PATH on every request (default app.db), so
tests can point it at a temp file. Tables are created on demand
and seeded when empty."""
import os, sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .ai import DISCLAIMER, triage_score
app = FastAPI(title="Hospital Management AI",
              description="Patients, doctors, appointments, beds and "
              "rule-based triage. " + DISCLAIMER)
SEED_DOCTORS = [("Dr. Ayesha Rahman", "Cardiology"),
                ("Dr. Rahim Uddin", "Medicine"),
                ("Dr. Nusrat Karim", "Pediatrics")]
SEED_PATIENTS = [("Karim Hossain", 45, "male", "+8801711000001", "A+"),
                 ("Fatima Begum", 32, "female", "+8801711000002", "B+"),
                 ("Tanvir Ahmed", 8, "male", "+8801711000003", "O+")]
SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (id INTEGER PRIMARY KEY AUTOINCREMENT,
name TEXT NOT NULL, age INTEGER NOT NULL, gender TEXT NOT NULL,
phone TEXT, blood_group TEXT);
CREATE TABLE IF NOT EXISTS doctors (id INTEGER PRIMARY KEY AUTOINCREMENT,
name TEXT NOT NULL, specialty TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS appointments (id INTEGER PRIMARY KEY AUTOINCREMENT,
patient_id INTEGER NOT NULL, doctor_id INTEGER NOT NULL,
date TEXT NOT NULL, reason TEXT,
FOREIGN KEY(patient_id) REFERENCES patients(id),
FOREIGN KEY(doctor_id) REFERENCES doctors(id));
CREATE TABLE IF NOT EXISTS beds (id INTEGER PRIMARY KEY, ward TEXT NOT NULL,
occupied INTEGER NOT NULL DEFAULT 0, patient_id INTEGER,
FOREIGN KEY(patient_id) REFERENCES patients(id));"""
def get_conn():
    conn = sqlite3.connect(os.environ.get("DB_PATH", "/tmp/app.db"))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    if not conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]:
        conn.executemany("INSERT INTO doctors (name, specialty) VALUES (?, ?)", SEED_DOCTORS)
    if not conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]:
        conn.executemany("INSERT INTO patients (name, age, gender, phone, blood_group)"
                         " VALUES (?, ?, ?, ?, ?)", SEED_PATIENTS)
    if not conn.execute("SELECT COUNT(*) FROM beds").fetchone()[0]:
        for i in range(1, 11):
            conn.execute("INSERT INTO beds (id, ward, occupied, patient_id) VALUES (?, ?, ?, ?)",
                         (i, "A" if i <= 5 else "B", 1 if i <= 3 else 0, i if i <= 3 else None))
    conn.commit()
    return conn
def rows(conn, sql, args=()):
    return [dict(r) for r in conn.execute(sql, args)]
def one(conn, sql, args=()):
    row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None
def must(conn, table, _id, label):
    if one(conn, f"SELECT id FROM {table} WHERE id = ?", (_id,)) is None:
        raise HTTPException(status_code=404, detail=f"{label} not found")
class PatientIn(BaseModel):
    name: str; age: int; gender: str; phone: str = ""; blood_group: str = ""
class AppointmentIn(BaseModel):
    patient_id: int; doctor_id: int; date: str; reason: str = ""
class TriageIn(BaseModel):
    age: int; symptoms: str
@app.get("/")
def root():
    return {"service": "hospital-management-ai", "docs": "/docs", "health": "/health"}
@app.get("/health")
def health():
    return {"status": "ok"}
@app.get("/patients")
def list_patients():
    with get_conn() as conn:
        return rows(conn, "SELECT * FROM patients ORDER BY id")
@app.post("/patients", status_code=201)
def create_patient(p: PatientIn):
    with get_conn() as conn:
        cur = conn.execute("INSERT INTO patients (name, age, gender, phone, blood_group)"
                           " VALUES (?, ?, ?, ?, ?)",
                           (p.name, p.age, p.gender, p.phone, p.blood_group))
        conn.commit()
        return one(conn, "SELECT * FROM patients WHERE id = ?", (cur.lastrowid,))
@app.get("/patients/{pid}")
def get_patient(pid: int):
    with get_conn() as conn:
        row = one(conn, "SELECT * FROM patients WHERE id = ?", (pid,))
        if row is None:
            raise HTTPException(404, "Patient not found")
        return row
@app.get("/doctors")
def list_doctors():
    with get_conn() as conn:
        return rows(conn, "SELECT * FROM doctors ORDER BY id")
@app.post("/appointments", status_code=201)
def create_appointment(a: AppointmentIn):
    with get_conn() as conn:
        must(conn, "patients", a.patient_id, "Patient")
        must(conn, "doctors", a.doctor_id, "Doctor")
        cur = conn.execute("INSERT INTO appointments (patient_id, doctor_id, date, reason)"
                           " VALUES (?, ?, ?, ?)", (a.patient_id, a.doctor_id, a.date, a.reason))
        conn.commit()
        return one(conn, "SELECT * FROM appointments WHERE id = ?", (cur.lastrowid,))
@app.get("/appointments")
def list_appointments():
    with get_conn() as conn:
        return rows(conn, "SELECT * FROM appointments ORDER BY id")
@app.get("/beds")
def list_beds():
    with get_conn() as conn:
        return rows(conn, "SELECT * FROM beds ORDER BY id")
@app.post("/beds/{bed_id}/assign/{patient_id}")
def assign_bed(bed_id: int, patient_id: int):
    with get_conn() as conn:
        must(conn, "patients", patient_id, "Patient")
        bed = one(conn, "SELECT * FROM beds WHERE id = ?", (bed_id,))
        if bed is None:
            raise HTTPException(404, "Bed not found")
        if bed["occupied"]:
            raise HTTPException(409, "Bed already occupied")
        conn.execute("UPDATE beds SET occupied = 1, patient_id = ? WHERE id = ?",
                     (patient_id, bed_id))
        conn.commit()
        return one(conn, "SELECT * FROM beds WHERE id = ?", (bed_id,))
@app.post("/triage")
def triage(t: TriageIn):
    return triage_score(t.age, t.symptoms)
@app.get("/ui")
def ui():
    return FileResponse(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"))
