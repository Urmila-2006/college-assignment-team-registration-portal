# College Team Registration Portal

A production-ready full-stack web application built with **React + Vite + Tailwind CSS**, **Python FastAPI**, and **PostgreSQL** for college student team registration, verification, immutable submission locking, and automated Excel reporting.

---

## Project Structure

```text
COLLEGE TEAM REGISTRATION PORTAL/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── 0001_initial_schema.py
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── alembic.ini
│   ├── app/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── dependencies.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── security.py
│   │   ├── seed.py
│   │   ├── routers/
│   │   │   ├── admin.py
│   │   │   ├── auth.py
│   │   │   ├── students.py
│   │   │   └── teams.py
│   │   └── services/
│   │       ├── excel_service.py
│   │       ├── student_import_service.py
│   │       ├── team_service.py
│   │       └── validation.py
│   ├── requirements.txt
│   └── tests/
│       └── test_portal.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── components/
        ├── context/
        ├── pages/
        │   ├── admin/
        │   └── student/
        └── services/
```

---

## Key Features

- **Student Authentication & First-Login Password Setup**:
  - Students must exist in PostgreSQL (preloaded by an administrator via CSV/Excel or single-entry form).
  - First-time login uses **Registration Number** + **Date of Birth (`DD-MM-YYYY`)**.
  - Passwords and initial DOB secrets are hashed with `bcrypt` (never stored in plain text).
  - First login requires setting a private password before accessing team registration.
  - Sessions use `HttpOnly`, `SameSite=Lax` signed JWT cookies.
- **Rules & Team Registration Flow**:
  - 9-point Rules & Regulations gate.
  - Dynamic Team Size selection (`2`, `3`, or `4` members) with logged-in student locked as **Member 1 (Team Leader)**.
  - Section radio buttons automatically resolve **Group A (`A1`, `A2`, `A3`)** vs **Group B (`A4`, `A5`, `A6`)**.
  - Real-time & backend verification against college PostgreSQL records, duplicate prevention, same-group rule, and gender diversity rule (at least 1 Male & 1 Female).
  - Review summary + confirmation checkbox + confirmation modal before submission.
- **Atomic Transactions & Permanent Locking**:
  - Row-level locks (`SELECT ... FOR UPDATE`) on student records and `team_counters`.
  - Separate sequential numbering per group: `GA-001`, `GA-002`, ... and `GB-001`, `GB-002`, ...
  - Failed submissions roll back cleanly without consuming a team number.
  - Submitted teams are permanently locked against student edits (`UNIQUE(student_id)` constraint in `team_members` + zero student edit endpoints).
- **Administrator Dashboard & Live Excel Reports**:
  - Separate secure admin login.
  - Real-time statistics (total students, total teams, Group A/B counts, 2/3/4-member counts, registered vs unregistered counts).
  - Bulk student upload (`.csv` / `.xlsx`) with downloadable template and per-row error reporting.
  - Searchable student directory and filterable team directory (by group, size, section, search).
  - Live `openpyxl` generation of 6 separate Excel reports (`Group_A_2_Members.xlsx` ... `Group_B_4_Members.xlsx`) plus single-click **ZIP** download.

---

## PostgreSQL Database Setup

1. Install **PostgreSQL 15+** (or 16/17) and ensure the PostgreSQL service is running on port `5432`.
2. Create the database (in `psql` or pgAdmin):
   ```sql
   CREATE DATABASE college_team_portal;
   ```
3. Copy `.env.example` to `backend/.env` and update `DATABASE_URL` and `JWT_SECRET_KEY`:
   ```env
   DATABASE_URL=postgresql+pg8000://postgres:YOUR_PASSWORD@localhost:5432/college_team_portal
   JWT_SECRET_KEY=replace-with-a-secure-random-64-char-secret
   DEFAULT_ADMIN_USERNAME=admin
   DEFAULT_ADMIN_PASSWORD=ChangeMe@2026
   ```

---

## Local Development Commands

### 1. Backend Setup (FastAPI + Alembic)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply PostgreSQL migrations
.\.venv\Scripts\python.exe -m alembic upgrade head

# Seed initial team_counters and default admin account
.\.venv\Scripts\python.exe -m app.seed

# Start FastAPI server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

### 2. Frontend Setup (React + Vite + Tailwind)

```powershell
cd frontend
npm install
npm run dev
```

Frontend will run on `http://localhost:5173` (with `/api` proxied to `http://127.0.0.1:8000`).

### 3. Running Backend Integration Tests

Ensure `TEST_DATABASE_URL` (or `DATABASE_URL`) points to a dedicated PostgreSQL test database (all test tables are reset cleanly per test run):

```powershell
cd backend
$env:TEST_DATABASE_URL="postgresql+pg8000://postgres:YOUR_PASSWORD@localhost:5432/college_team_portal_test"
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Production Deployment Instructions

1. **PostgreSQL**: Provision a managed PostgreSQL instance (RDS, Cloud SQL, Neon, or self-hosted with TLS) and set `DATABASE_URL` in environment variables.
2. **Database Migrations**: Run `alembic upgrade head` and `python -m app.seed` during release deployment.
3. **Backend**:
   - Set `COOKIE_SECURE=true` when serving over HTTPS.
   - Set `CORS_ORIGINS=https://your-college-domain.edu`.
   - Set a strong random `JWT_SECRET_KEY` and change `DEFAULT_ADMIN_PASSWORD`.
   - Run with Uvicorn/Gunicorn behind Nginx or a cloud load balancer:
     ```bash
     uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
     ```
4. **Frontend**:
   - Set `VITE_API_BASE_URL=https://api.your-college-domain.edu` (or serve from same origin via Nginx `/api` reverse proxy).
   - Build static assets:
     ```bash
     cd frontend
     npm run build
     ```
   - Serve `frontend/dist` with Nginx, Caddy, or a CDN.

---

## Railway Two-Service Deployment Guide

Deploy this repository as **two separate services** in the same Railway project (`https://github.com/Urmila-2006/college-assignment-team-registration-portal`), alongside a managed **PostgreSQL** service:

### Service 1: Backend (`Root Directory: backend`)
- **Config files**: `backend/railway.toml`, `backend/Procfile`, `backend/start.py`
- **Build**: Railpack/Nixpacks installs `backend/requirements.txt`
- **Start Command**: `python start.py` (runs `alembic upgrade head`, then starts Uvicorn on `0.0.0.0:$PORT` with proxy headers enabled)
- **Health Check Path**: `/health`
- **Required Variables**:
  - `ENVIRONMENT=production`
  - `DATABASE_URL=${{Postgres.DATABASE_URL}}`
  - `JWT_SECRET_KEY=<64-char random secret>`
  - `COOKIE_SECURE=true`
  - `COOKIE_SAMESITE=none`
  - `FRONTEND_URL=https://<your-frontend-service>.up.railway.app`
  - `CORS_ORIGINS=https://<your-frontend-service>.up.railway.app`
  - `DEFAULT_ADMIN_USERNAME`, `DEFAULT_ADMIN_EMAIL`, `DEFAULT_ADMIN_PASSWORD`
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS`, `SMTP_USE_SSL`

### Service 2: Frontend (`Root Directory: frontend`)
- **Config files**: `frontend/railway.toml`, `frontend/Procfile`, `frontend/server.mjs`
- **Build Command**: `npm ci && npm run build`
- **Start Command**: `npm run start` (serves `frontend/dist` on `0.0.0.0:$PORT` with SPA history fallback and `/health`)
- **Health Check Path**: `/health`
- **Required Variables** (set before building so Vite embeds them):
  - `VITE_API_BASE_URL=https://<your-backend-service>.up.railway.app`
  - `VITE_CONTACT_EMAIL=<optional support email>`
