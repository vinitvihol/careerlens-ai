# AGENTS.md — CareerLens AI Repository Instructions

Workspace root: `c:\Users\vinit\Downloads\careerlens-ai` (Windows PowerShell). Python interpreter: `.\.venv\Scripts\python.exe`.

## Core Invariants
1. **Default Engine (`JM-1` vs `JM-3` Beta):** `MATCHING_ENGINE_VERSION` must remain `"jm1"` by default; `jm3` (`v2.2-esco-onet` + occupation/seniority/explanations) is opt-in via `engine_version=jm3`. Preserve `0.0` JM-1 regression parity on every change.
2. **Anti-Leakage Rule:** Do NOT inspect or iterate rules on frozen Stage 2/Stage 3 evaluation benchmarks (`tests/backend/jm3_stage2_external_holdout.json`, `tests/backend/jm3_stage3_test_benchmark.json`). Iterate only on `tests/backend/jm4_phase4c_dev_val.json` or fresh independent splits, then run `tests/backend/eval_jm3_stage3.py` once read-only after freezing code.
3. **Security & Contracts:** Preserve response schemas, CSP/security headers in `frontend/next.config.ts` and `backend/app/main.py`, `Cache-Control: no-store` on `/api/auth`, `/api/resumes`, `/api/matches`, and zero secret exposure.
4. **Scope Discipline:** Do not modify database schemas, `.env`, or UI themes (`Optical Precision 2.0`, `prefers-reduced-motion`) unless explicitly requested.

## Verification Checklist
- **Backend:** `.\.venv\Scripts\python.exe -m unittest discover -s tests/backend -v` (expected: `96/96` OK)
- **Migrations:** `Push-Location backend; ..\.venv\Scripts\python.exe -m alembic check; Pop-Location`
- **Frontend:** `Push-Location frontend; npx tsc --noEmit; npm run lint; npm run build; Pop-Location`
- **Production Headers:** Verify live HTTP headers on `next start` + `uvicorn` (`/api/auth`, `/api/resumes`, `/api/matches` must carry `Cache-Control: no-store`; Next.js prod CSP must omit `'unsafe-eval'`).

## Current State Summary (JM-4 Phases 4A–4D Complete)
- PostgreSQL `careerlens_ai`: 378 live tech jobs.
- Known deferred items for deployment/interviews: `sessionStorage` JWT (pending HttpOnly cookies), single-process in-memory rate limiter (needs Redis for multi-worker), `~929 MB` hybrid CPU RSS footprint, `7` hybrid / `12` deterministic OOS top-3 intrusions and `1` senior-to-intern edge case on frozen Stage 3.
