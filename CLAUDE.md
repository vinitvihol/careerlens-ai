# CLAUDE.md — CareerLens AI Engineering Guide

This repository contains **CareerLens AI** (Next.js 16 + FastAPI + PostgreSQL 18 + CPU-only local hybrid matching).

## Non-Negotiable Guardrails
- **Matching Engine Default:** Keep `MATCHING_ENGINE_VERSION = "jm1"` as the default in [config.py](file:///c:/Users/vinit/Downloads/careerlens-ai/backend/app/services/matching/config.py) and UI initial state (`jm3` remains selectable Beta). Never change the default without explicit approval.
- **Evaluation Integrity:** NEVER tune scoring weights, regexes, or taxonomy rules against the frozen evaluation datasets (`tests/backend/jm3_stage2_external_holdout.json`, `tests/backend/jm3_stage3_test_benchmark.json`, `tests/backend/jm3_stage2_splits.json` `test`). Any new calibration must use independent dev/val data (`tests/backend/jm4_phase4c_dev_val.json` or newer).
- **Secrets & DB Safety:** Never read, print, or commit `.env` or `frontend/.env.local`. Never run destructive DB commands on PostgreSQL `careerlens_ai`.
- **Resumes Isolation:** Always preserve user-scoped ownership (`404` on cross-user access), PDF magic-byte/page/size validation, and PII redaction in `text_preprocessing.py`.

## Project Layout
- `frontend/src/` — Next.js App Router (`Optical Precision 2.0` design system), landing page, `/dashboard`, `/dashboard/resume-analyzer`, `/dashboard/job-discovery`, `/dashboard/job-matching` (`engine_version` JM-1/JM-3 switcher), `/dashboard/settings`.
- `backend/app/` — FastAPI routes (`/api/health`, `/api/auth/*`, `/api/resumes/*`, `/api/jobs/*`, `/api/matching/health`, `/api/matches*`), SQLAlchemy 2.x models, Alembic migrations, security headers & rate limiting.
- `backend/app/services/matching/` — Lazy CPU `all-MiniLM-L6-v2` semantic matcher, `bm25s` lexical matcher, `v1.0` (`jm1`) & `v2.2-esco-onet` (`jm3`) skill/occupation/seniority engines, calibrated scorer.
- `tests/backend/` — `unittest` suite (`96` tests covering auth, DB models, resumes, jobs, matching, Stage 2/3, security hardening, perf parity, Phase 4C quality).

## Essential Commands (Windows PowerShell)
```powershell
# Full backend tests (96 tests; uses PostgreSQL & local MiniLM cache)
.\.venv\Scripts\python.exe -m unittest discover -s tests/backend -v

# Schema check (run inside backend/)
Push-Location backend; ..\.venv\Scripts\python.exe -m alembic check; Pop-Location

# Frontend verification (run inside frontend/)
Push-Location frontend; npx tsc --noEmit; npm run lint; npm run build; Pop-Location
```

## Known Deferred Limitations (Pre-Deployment)
1. **Auth Transport:** Frontend JWT uses browser `sessionStorage`; migrate to HttpOnly cookies before production multi-user launch.
2. **Rate Limiter:** `backend/app/core/rate_limit.py` is single-process in-memory; swap for Redis when running multiple Uvicorn workers.
3. **Matching Edge Cases (JM-3 Beta):** Stage 3 frozen eval still has `7` hybrid (`12` deterministic) OOS top-3 intrusions and `1` senior-to-intern edge case on small pools.
4. **Memory Footprint:** CPU `all-MiniLM-L6-v2` + PyTorch uses `~929 MB` RSS per worker process (`MATCHING_SEMANTIC_ENABLED=false` disables it cleanly).
5. **Resume Analyzer Sync:** `resume_analyzer.py` extraction has not yet been synchronized to taxonomy v2.2.
