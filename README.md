# Transport LR Management & Customer Tracking MVP

A production-minded MVP that replaces carbon-copy Lorry Receipt (LR) books for a small Indian road transport company with a digital workflow:

- Generate professional PDF Lorry Receipts
- Prevent duplicate LR numbers (database-backed, concurrency-safe)
- Customer tracking via public tracking links (no account required)
- Shipment status management with full audit history
- WhatsApp sharing (click-to-chat) of tracking links

## Tech stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Backend:** Python, FastAPI
- **Database:** PostgreSQL (SQLAlchemy + Alembic) — SQLite works for local dev
- **PDF:** ReportLab
- **Auth:** session-based (JWT in httpOnly cookie), bcrypt password hashing
- **Deployment:** Docker + Docker Compose

## Project layout

```
transport-lr/
├── backend/              # FastAPI application
│   ├── app/
│   │   ├── main.py               # App entry, startup seed, CORS
│   │   ├── database.py           # SQLAlchemy engine/session
│   │   ├── models.py             # SQLAlchemy models + status constants
│   │   ├── schemas.py            # Pydantic schemas
│   │   ├── crud.py               # DB operations incl. LR number generation
│   │   ├── auth.py               # Password hashing, JWT, current user
│   │   ├── pdf_service.py        # ReportLab LR PDF generation
│   │   ├── api/                  # Route modules (auth, company, lrs, tracking, dashboard)
│   │   └── core/config.py        # Pydantic settings from env
│   ├── alembic/                  # Database migrations
│   ├── tests/                    # Pytest suite
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env                      # local dev (sqlite)
├── frontend/             # React + Vite + TypeScript + Tailwind
│   ├── src/
│   │   ├── pages/        # Login, Layout, Dashboard, LRCreate, LRDetail, Settings, Tracking
│   │   ├── context/      # AuthContext
│   │   ├── services/     # axios API client
│   │   ├── types.ts
│   │   ├── App.tsx, main.tsx, index.css
│   │   └── ...
│   ├── dist/             # production build
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
├── docker-compose.yml    # postgres + backend + frontend
├── .env.example
└── README.md
```

## Core features

- **Company setup:** name, logo, address, phone, GSTIN, LR prefix, next sequence, terms & conditions (printed on every LR)
- **Dashboard:** stats (total, in transit, delivered, awaiting dispatch), searchable/filterable LR table, "Create New LR" button
- **LR creation:** grouped form (receipt, consignor, consignee, shipment), draft save reserves the next LR number, finalize makes it permanent
- **LR number generation:** `LR-<year>-<seq>` (e.g. `LR-2026-00001`), `SELECT FOR UPDATE` row lock + unique constraint prevent duplicates even under concurrency; DB is source of truth
- **PDF generation:** professional A4 LR with branding, consignor/consignee, goods, vehicle, weights, freight, terms, signature areas; preview & download
- **Shipment tracking:** public URL `/track/<secure-random-token>` (no sequential IDs), mobile-first progress timeline, status history, no confidential data exposed
- **Status management:** Booked → Dispatched → In Transit → Out for Delivery → Delivered → Delivery Exception, with history + audit trail
- **WhatsApp:** click-to-chat link with prefilled message (manual send; optional future API integration interface)
- **Security:** auth for dashboard, bcrypt password hashing, server-side validation, rate limiting on public tracking, CORS, audit logging, env-based secrets

## Quick start (local, SQLite)

No PostgreSQL required for a quick local try — the backend defaults to a file-based SQLite DB.

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# DATABASE_URL defaults to sqlite in backend/.env
uvicorn app.main:app --reload --port 8000
```

The app creates tables and seeds demo data on startup.

### Frontend
```bash
cd frontend
npm install
npm run dev   # http://localhost:5173 (Vite dev server with /api proxy)
```

To run the built app instead (single origin, no CORS needed):

```bash
cd frontend
npm run build
npm start     # http://localhost:5173, proxies /api to http://127.0.0.1:8000
```

Set `BACKEND_URL` if the API runs elsewhere.

### Demo credentials
- Admin: `admin@transport.com` / `admin123`
- Employee: `employee@transport.com` / `employee123`

## Run with Docker (PostgreSQL)

```bash
cp .env.example .env   # adjust secrets as needed
docker compose up --build
```

- Backend API: http://localhost:8000
- Frontend: http://localhost:5173
- Postgres: localhost:5432

The backend runs `alembic upgrade head` on startup, then seeds demo data.

## Running tests

```bash
cd backend
source .venv/bin/activate
python -m pytest tests/ -v
```

Covers: LR creation, duplicate LR prevention, concurrent LR creation, PDF generation, secure tracking URL + confidential-data exclusion, status transitions + history preservation, unauthorized access, WhatsApp URL.

Frontend typecheck:

```bash
cd frontend
npm run typecheck
```

## Deployment

1. Set production values in `.env` (or environment variables): `DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`, `FRONTEND_URL`, `BACKEND_URL`.
2. Run `docker compose up -d` (PostgreSQL + backend + frontend).
3. For a production front-end serve, build the frontend (`npm run build`) and serve `dist/` behind Nginx/Caddy, or use the Vite preview server for small deployments.

## Features requiring external services

The MVP is self-contained and does **not** require any paid external service to operate:

- **WhatsApp:** Stage 1 uses WhatsApp click-to-chat (`wa.me`) — the employee completes the send manually in WhatsApp. No WhatsApp Business API account is needed.
- **Stage 2 (optional):** A clean backend hook exists for a future WhatsApp Business Platform integration; it is not wired unless you configure credentials.
- **Email/SMS:** Not implemented.
- **Live GPS tracking:** Not implemented (manual status updates only).

## Database

Run migrations:
```bash
cd backend
alembic upgrade head
```

Seed/demo data is created automatically on first startup (3 sample LRs, admin + employee users).
