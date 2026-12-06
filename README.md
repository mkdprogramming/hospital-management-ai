# Hospital Management AI

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED)
![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-CI-green)

A small but real hospital management API: patients, doctors, appointments, bed occupancy, and a rule-based triage helper — built with FastAPI and SQLite.

## What

A lightweight backend for a small hospital or clinic. Register patients, list doctors, book appointments, track beds (admit / discharge), and get a triage priority from symptoms. No fake AI keys and no external services: triage is a transparent local heuristic in `src/ai.py`.

> **Disclaimer:** Triage is a demo heuristic only — **NOT medical advice / not a diagnosis**. Seek real medical care for any concerning symptoms.

## Features

- Patient registration and lookup
- Seeded doctors (Cardiology, Medicine, Pediatrics)
- Appointment booking with patient + doctor validation
- Bed list with occupancy summary, admit / discharge
- Rule-based triage scoring (chest pain, breathlessness, fever, age)
- SQLite storage via stdlib `sqlite3`, DB path from `DB_PATH` env var
- Automatic interactive docs at `/docs` (Swagger UI)

## Architecture

```
Client / curl / tests
        |
        v
  FastAPI app (src/main.py)  -- HTTP + validation (Pydantic)
        |            |
        |            +-- src/ai.py  (triage_score: local heuristic)
        v
  SQLite (stdlib sqlite3, DB_PATH env, default app.db)
  tables: patients, doctors, appointments, beds
  seeded on first use when empty
```

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| API framework | FastAPI |
| Server | Uvicorn |
| Database | SQLite (stdlib `sqlite3`) |
| Validation | Pydantic (via FastAPI) |
| Tests | pytest + httpx (FastAPI TestClient) |
| Containers | Docker, Docker Compose |
| CI | GitHub Actions |

## Quickstart

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API docs, or:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/doctors
```

## Docker

```bash
docker build -t hospital-management-ai .
docker run -p 8000:8000 hospital-management-ai
# or
docker compose up --build
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Service info |
| GET | `/health` | Health check |
| GET | `/patients` | List patients |
| POST | `/patients` | Create patient (201) |
| GET | `/patients/{id}` | Get one patient |
| GET | `/doctors` | List doctors (seeded) |
| GET | `/appointments` | List appointments |
| POST | `/appointments` | Book appointment (201; validates patient + doctor) |
| POST | `/triage` | Triage score + priority |
| GET | `/beds` | Beds + occupancy summary |
| POST | `/beds/{bed_id}/admit` | Admit a patient to a bed |
| POST | `/beds/{bed_id}/discharge` | Discharge a bed |

### Triage example

```bash
curl -X POST http://127.0.0.1:8000/triage \
  -H 'Content-Type: application/json' \
  -d '{"age": 60, "symptoms": ["fever"], "temperature_c": 39.5,
       "has_chest_pain": true, "has_breathlessness": true}'
```

```json
{"score": 95, "priority": "critical",
 "recommended_action": "Seek emergency care immediately (call emergency services).",
 "disclaimer": "Demo heuristic only — not medical advice, not a diagnosis. Seek real medical care for any concerning symptoms."}
```

Scoring: chest pain +40, breathlessness +30, temperature ≥ 39 °C +20, age ≥ 65 or ≤ 5 +15, fever/cough +5 each. Priority: critical ≥ 70, high ≥ 45, medium ≥ 20, otherwise low.

## Project Structure

```
hospital-management-ai/
├── src/
│   ├── __init__.py
│   ├── main.py        # FastAPI app, SQLite storage, all endpoints
│   └── ai.py          # Rule-based triage heuristic (demo only)
├── tests/
│   └── test_app.py    # pytest + TestClient (8 tests)
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── LICENSE
├── README.md
└── requirements.txt
```

## Roadmap

- [ ] Optional OpenAI-backed triage behind `OPENAI_API_KEY` (opt-in only)
- [ ] JWT auth and role-based access (admin / doctor / receptionist)
- [ ] Appointment reminders and doctor availability slots
- [ ] PostgreSQL option and Alembic migrations
- [ ] Frontend dashboard

## License

MIT — see [LICENSE](LICENSE).

---

Built by Md Muktadir Rahman — AI Software Engineer | DevOps

## Demo UI

A static demo page is included at `static/index.html`, served by the app at **GET `/ui`**
(e.g. `http://localhost:8000/ui`). It calls only the endpoints already defined in `src/main.py`
and needs no build step or CDN. Full API docs remain at `/docs`.
