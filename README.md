# careerlens-ai
AI-powered career intelligence platform for resume analysis, intelligent job matching, skill gap identification, personalized career insights, and application tracking.

---

## Project Architecture (Milestone 2 Foundation)

```text
careerlens-ai/
├── frontend/               # Next.js (App Router, TypeScript, Tailwind CSS, shadcn/ui)
├── backend/                # Python FastAPI REST API
│   └── app/
│       ├── api/routes/     # HTTP route handlers (e.g. /api/health)
│       ├── core/           # Environment & CORS configuration
│       ├── schemas/        # Pydantic request/response models
│       ├── services/       # Business logic services
│       └── main.py         # FastAPI entry point & error handlers
├── ml/                     # Future AI/ML modules (parsing, extraction, matching)
├── tests/                  # Automated backend and ML tests
├── data/uploads/           # Local resume uploads (gitignored)
├── docs/                   # Architecture & setup documentation
└── scripts/                # Utility scripts
```

## Required Software

- **Python** 3.12+ (virtual environment at `.venv/`)
- **Node.js** 20+ (tested on Node.js v24.14.0) and **npm**
- **Git**

> **Note:** PostgreSQL and AI/ML model dependencies are intentionally deferred to upcoming milestones.

## Installation

### 1. Backend (Python `.venv`)

From the repository root (`careerlens-ai/`):

```powershell
# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install Milestone 2 backend dependencies
pip install -r backend/requirements.txt
```

### 2. Frontend (Next.js)

From the `frontend/` directory:

```powershell
cd frontend
npm install
```

## Environment Variables

Example configuration files are provided without secrets:
- Root template: [`.env.example`](.env.example)
- Frontend template: [`frontend/.env.example`](frontend/.env.example)

To configure local environment variables:

1. **(Optional) Backend:** Copy `.env.example` to `.env` at the repository root if you want to customize `CORS_ORIGINS`, `ENVIRONMENT`, or `API_PREFIX`.
2. **Frontend:** Copy `frontend/.env.example` to `frontend/.env.local`:

```powershell
# Inside frontend/
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```

## Running the Application Locally

Run the backend and frontend in two separate terminals:

### Start Backend (FastAPI + Uvicorn)

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

### Start Frontend (Next.js)

From `frontend/`:

```powershell
npm run dev
```

## Local Development URLs

| Service | URL | Purpose |
| :--- | :--- | :--- |
| **Landing Page** | http://localhost:3000 | Public product overview & live API badge |
| **Dashboard Overview** | http://localhost:3000/dashboard | SaaS workspace foundation (sample preview data) |
| **Backend API Root** | http://127.0.0.1:8000 | Basic service metadata |
| **API Health Check** | http://127.0.0.1:8000/api/health | Live JSON health payload |
| **Swagger UI (Docs)** | http://127.0.0.1:8000/docs | Interactive OpenAPI documentation |

## API Health-Check Endpoint

`GET /api/health` returns JSON confirming the FastAPI backend is reachable:

```json
{
  "status": "ok",
  "service": "CareerLens AI API",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-11-28T07:00:00Z",
  "database": "not_configured"
}
```

The Next.js frontend reads `NEXT_PUBLIC_API_BASE_URL`, calls `GET /api/health` on load, and displays **Connected** when FastAPI responds or **Disconnected** when the backend is offline.

## Verification Commands

From `frontend/`:

```powershell
npm run lint
npx tsc --noEmit
npm run build
```

See [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) and [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md) for full architecture and collaboration rules.
