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
    conn = sqlite3.connect(os.environ.get("DB_PATH", "app.db"))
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
    age: int = 0; symptoms: list[str] = Field(default_factory=list)
    temperature_c: float | None = None
    has_chest_pain: bool = False; has_breathlessness: bool = False
class AdmitIn(BaseModel):
    patient_id: int

@app.get("/")
def root():
    return {"name": "Hospital Management AI", "status": "ok", "docs": "/docs"}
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
@app.get("/patients/{patient_id}")
def get_patient(patient_id: int):
    with get_conn() as conn:
        patient = one(conn, "SELECT * FROM patients WHERE id = ?", (patient_id,))
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient
@app.get("/doctors")
def list_doctors():
    with get_conn() as conn:
        return rows(conn, "SELECT * FROM doctors ORDER BY id")
@app.get("/appointments")
def list_appointments():
    with get_conn() as conn:
        return rows(conn, "SELECT * FROM appointments ORDER BY id")
@app.post("/appointments", status_code=201)
def create_appointment(p: AppointmentIn):
    with get_conn() as conn:
        must(conn, "patients", p.patient_id, "Patient")
        must(conn, "doctors", p.doctor_id, "Doctor")
        cur = conn.execute("INSERT INTO appointments (patient_id, doctor_id, date, reason)"
                           " VALUES (?, ?, ?, ?)", (p.patient_id, p.doctor_id, p.date, p.reason))
        conn.commit()
        return one(conn, "SELECT * FROM appointments WHERE id = ?", (cur.lastrowid,))
@app.post("/triage")
def triage(p: TriageIn):
    return triage_score(age=p.age, symptoms=p.symptoms, temperature_c=p.temperature_c,
                        has_chest_pain=p.has_chest_pain, has_breathlessness=p.has_breathlessness)
@app.get("/beds")
def list_beds():
    with get_conn() as conn:
        beds = rows(conn, "SELECT * FROM beds ORDER BY id")
    occupied = sum(1 for b in beds if b["occupied"])
    return {"beds": beds, "summary": {"total": len(beds), "occupied": occupied,
                                       "available": len(beds) - occupied}}
@app.post("/beds/{bed_id}/admit")
def admit_bed(bed_id: int, p: AdmitIn):
    with get_conn() as conn:
        bed = one(conn, "SELECT * FROM beds WHERE id = ?", (bed_id,))
        if bed is None:
            raise HTTPException(status_code=404, detail="Bed not found")
        if bed["occupied"]:
            raise HTTPException(status_code=400, detail="Bed already occupied")
        must(conn, "patients", p.patient_id, "Patient")
        conn.execute("UPDATE beds SET occupied = 1, patient_id = ? WHERE id = ?",
                     (p.patient_id, bed_id))
        conn.commit()
        return one(conn, "SELECT * FROM beds WHERE id = ?", (bed_id,))
@app.post("/beds/{bed_id}/discharge")
def discharge_bed(bed_id: int):
    with get_conn() as conn:
        if one(conn, "SELECT * FROM beds WHERE id = ?", (bed_id,)) is None:
            raise HTTPException(status_code=404, detail="Bed not found")
        conn.execute("UPDATE beds SET occupied = 0, patient_id = NULL WHERE id = ?", (bed_id,))
        conn.commit()
        return one(conn, "SELECT * FROM beds WHERE id = ?", (bed_id,))

@app.get("/ui")
def ui():
    return FileResponse(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"))
