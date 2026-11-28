# CareerLens AI — Development Guide (Milestone 2)

## 1. Frontend Architecture (`frontend/src/`)

- `app/layout.tsx` & `app/globals.css`: Global fonts, Tailwind CSS v4 theme tokens (deep navy dark mode default + light theme support), and `ThemeProvider`.
- `app/page.tsx`: Public landing page composed of modular sections (`components/landing/*`).
- `app/dashboard/layout.tsx`: Shared responsive sidebar + top navigation shell (`DashboardShell`).
- `app/dashboard/page.tsx`: Overview page displaying clearly labelled demonstration data plus live FastAPI connectivity.
- `app/dashboard/<module>/page.tsx`: Dedicated foundation routes for all 8 dashboard sections (`resume-analyzer`, `job-discovery`, `job-matching`, `skill-gap-analysis`, `applications`, `analytics`, `settings`).
- `lib/api-client.ts` & `hooks/use-backend-health.ts`: Reusable fetch client with timeout/error handling and live `/api/health` state hook.

## 2. Backend Architecture (`backend/app/`)

- `core/config.py`: `pydantic-settings` `Settings` class reading root `.env` with safe defaults.
- `schemas/health.py`: Typed Pydantic response and error schemas.
- `services/health_service.py`: Health status builder reporting UTC timestamp and `"not_configured"` database status.
- `api/routes/health.py`: `GET /api/health` route handler.
- `main.py`: FastAPI application factory, `CORSMiddleware` for `localhost:3000` / `127.0.0.1:3000`, and global JSON exception handlers.

## 3. Milestone 2 Scope Boundaries

- No PostgreSQL or SQLAlchemy models are installed or configured yet.
- No authentication system is active yet (the landing page Sign In button displays an honest placeholder notice).
- Dashboard metrics use static demonstration fixtures defined in `frontend/src/lib/demo-data.ts`.
