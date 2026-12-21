# CampusSync – Smart Campus Resource and Service Management System

CampusSync is a full-stack, role-aware college resource-sharing and campus service platform built with **React + TypeScript + Vite + Tailwind CSS** on the frontend and **Python + Flask + SQLAlchemy + MySQL** on the backend.

> **Project Status:** Phases 0 through 9 are implemented and verified (plus passenger pickup pinning in Ride Sharing). Phases 10–18 are planned on the roadmap in [docs/PROGRESS.md](docs/PROGRESS.md).

---

## Implemented Modules & Features

- **Core Foundation & Security (Phases 1–2)**
  - Modular Flask app factory (`create_app`), versioned `/api/v1` blueprints, structured JSON error handling, CORS, and `Flask-Limiter` rate limiting.
  - Argon2id password hashing (`argon2-cffi`), HS256 JWT authentication (`PyJWT`) with `token_version` revocation, and audit logging (`audit_logs`).
  - Backend-enforced RBAC for `STUDENT`, `FACULTY` (`LECTURER` / `HOD` designations — keeping `HOD` non-admin), and `ADMINISTRATOR`.
  - No public self-registration; mandatory first-login password change for admin-provisioned accounts.
- **Admin User Management & Excel Import (Phase 3)**
  - Department CRUD (`/api/v1/departments/`), admin user search/creation/status/password resets (`/api/v1/admin/users/`).
  - Multi-sheet `.xlsx` bulk importer (`pandas` + `openpyxl`) for `STUDENT`, `FACULTY`, and `DEPARTMENT` sheets with configurable column mapping, row-level validation preview, atomic transactions, `secrets`-generated temporary passwords, Fernet-encrypted one-time credential reports (`410 GONE` after single retrieval), and downloadable error reports.
- **Dashboards, Profile & Notifications Shell (Phase 4)**
  - Responsive sidebar/topbar `AppLayout` with Light/Dark theme persistence (`localStorage`).
  - Live database-backed role dashboards (`STUDENT`, `FACULTY` Lecturer, `FACULTY` HOD, `ADMINISTRATOR`).
  - Self-service profile view/edit restricted to permitted personal fields (`phone`, `bio`, `avatar_url`).
- **Resource Exchange (Phase 5)**
  - Share, lend, borrow, or exchange campus items across 6 categories (`BOOKS`, `ELECTRONICS`, `LAB_EQUIPMENT`, `STATIONERY`, `SPORTS_EQUIPMENT`, `OTHER`).
  - Magic-byte validated image uploads served strictly via authenticated endpoints, atomic borrow approval & return tracking, user reporting, and admin moderation.
- **Lost and Found (Phase 6)**
  - Report `LOST` or `FOUND` items with verification prompts and validated images without exposing personal contact details publicly.
  - Claim verification workflow, participant-only protected in-app messaging, resolution tracking, suspicious claim flagging, and admin dispute resolution.
- **Campus Ride Sharing with OpenStreetMap (Phase 7)**
  - Free OpenStreetMap + Leaflet + React Leaflet interactive maps with OSRM driving routes (auto-`fitBounds`, cased blue road polyline, automatic route calculation, turn-by-turn directions) and Nominatim geocoding.
  - 24-hour DB caching (`geo_route_cache`), rate-limited search, honest fallback when routing is unavailable (never fabricating routes), transaction-safe seat decrement/restoration (`with_for_update()`), passenger map-pinned pickup points, and admin moderation.
- **Unified Campus Bulletin (Phase 8)**
  - Shared `bulletins` architecture with `notice_details` and `event_details` (`All`, `Notices`, `Events`, `My Posts`, and Admin `Archive`).
  - Direct publishing by Faculty (`LECTURER` & `HOD`) and Admins, college-wide event visibility with external **Google Forms** registration URLs only (no internal event seat booking), backend-enforced automatic expiry, PDF/poster uploads, unread indicators, and live in-app notifications.
- **Complaint Management (Phase 9)**
  - Submit complaints across 8 campus categories with optional PDF/image evidence.
  - Strict privacy (reporter, assigned staff, and admins only), admin department/staff assignment, status lifecycle (`SUBMITTED` -> `UNDER_REVIEW` -> `ASSIGNED` -> `IN_PROGRESS` -> `RESOLVED` / `REJECTED` -> `REOPENED`), resolution remarks, full audit history, and notifications.

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, TanStack Query, Lucide React, Leaflet, React Leaflet, Vitest, React Testing Library
- **Backend:** Python 3.10, Flask 3, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-CORS, Flask-Limiter, PyMySQL, Argon2id (`argon2-cffi`), PyJWT, pandas, openpyxl, Pytest
- **Database:** MySQL 8.0 (production/development), SQLite in-memory (isolated test suite)

---

## Repository Structure

```text
CampusSync/
├── backend/
│   ├── app/
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── routes/          # Flask Blueprints (/api/v1/*)
│   │   ├── services/        # Business logic & transactions
│   │   ├── middleware/      # JWT & RBAC decorators
│   │   ├── utils/           # Hashing, uploads, audit logs, errors
│   │   ├── cli.py           # flask seed-admin command
│   │   ├── config.py
│   │   └── extensions.py
│   ├── migrations/          # Alembic schema migrations
│   ├── tests/               # Pytest unit & integration tests
│   ├── .env.example
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   └── types/
│   ├── .env.example
│   ├── package.json
│   └── vite.config.ts
└── docs/
    └── PROGRESS.md
```

---

## Local Setup (Windows PowerShell)

### 1. Prerequisites
- Python 3.10+
- Node.js 20+ & npm
- MySQL Server 8.0

### 2. Database & Backend Setup
Create the MySQL database:
```sql
CREATE DATABASE IF NOT EXISTS campussync_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

In PowerShell at `backend/`:
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with your local SECRET_KEY and MySQL DB_USER / DB_PASSWORD

# Apply database migrations
.\.venv\Scripts\flask.exe --app run.py db upgrade

# Seed the initial Administrator account (no public signup exists)
.\.venv\Scripts\flask.exe --app run.py seed-admin

# Start Flask API server (http://127.0.0.1:5000)
.\.venv\Scripts\python.exe run.py
```

### 3. Frontend Setup
In a second PowerShell window at `frontend/`:
```powershell
npm install
npm run dev
```

Open **http://localhost:5173/login** in your browser (health status check is available at **http://localhost:5173/status**).

---

## Running Tests

```powershell
# Backend test suite (30 tests)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend test suite (11 tests) and TypeScript/Vite build
cd ..\frontend
npm test
npm run build
```
