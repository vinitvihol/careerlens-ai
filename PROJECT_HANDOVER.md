# CareerLens AI — Project Handover & JM-4 Release-Readiness Checkpoint

**Checkpoint Date:** 2026-12-18  
**Repository:** `c:\Users\vinit\Downloads\careerlens-ai` (`https://github.com/vinitvihol/careerlens-ai.git`)  
**Git Branch:** `main`  
**Base HEAD Commit:** `96d94c0e2ddd04b2a4913dc25e9152dc10035bc4`  
**Working Tree State:** Complete uncommitted **JM-1**, **JM-2**, **JM-3 (Stages 1–3)**, and **JM-4 (Phases 4A–4D)** changes ready for review/commit. Zero commits, pushes, migrations, or `.env` edits performed.

---

## 1. Architecture & Technology Stack

### Frontend (`frontend/`)
- **Framework:** Next.js `16.4.6` (App Router, Turbopack), React `19.3.0`, TypeScript `^5`, Tailwind CSS `4.3.3`, shadcn/ui, Lucide React `^1.83.0`
- **Design System:** **Optical Precision 2.0** (`Obsidian Precision` dark / `Editorial Ivory` light themes, `prefers-reduced-motion` compliant motion primitives in [globals.css](file:///c:/Users/vinit/Downloads/careerlens-ai/frontend/src/app/globals.css))
- **Security Headers:** Configured in [next.config.ts](file:///c:/Users/vinit/Downloads/careerlens-ai/frontend/next.config.ts) (`Content-Security-Policy` without `'unsafe-eval'` in production `next start`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`)
- **Session Transport:** JWT Bearer tokens in browser `sessionStorage` validated via `GET /api/auth/me` (HttpOnly cookie migration deferred to production hardening)

### Backend (`backend/`)
- **Framework:** FastAPI, Uvicorn, Pydantic Settings, Python `3.12.7` (`.venv/`)
- **Database:** PostgreSQL `18.3` (`careerlens_ai`, **378 live real jobs** from Remotive, Jobicy, Himalayas), SQLAlchemy `2.x`, `psycopg 3`, Alembic (`alembic check` clean)
- **Security Hardening (Phase 4A):** Argon2 password hashing, HS256 JWT validation, production docs disabled, sanitized validation errors, IP rate limiting (`backend/app/core/rate_limit.py`), private-route `Cache-Control: no-store` / `Pragma: no-cache`, restricted CORS headers/methods, upload page/size guards (`max_pages`, 5 MB limit)
- **Hybrid Matching Engine (`backend/app/services/matching/`):**
  - **Default (`MATCHING_ENGINE_VERSION="jm1"`):** Skill Intelligence (`v1.0`) + CPU `all-MiniLM-L6-v2` + BM25S (`0.50 / 0.35 / 0.15`)
  - **Opt-In Beta (`engine_version=jm3`):** ESCO v1.2.1 & O\*NET taxonomy `v2.2-esco-onet`, occupation classification across 6 tech families + OOS/uncertain abstention, evidence-grounded seniority alignment, structured rationales & uncertainty reporting (`0.45 / 0.20 / 0.15 / 0.12 / 0.08`)

---

## 2. Completed Milestones

| Milestone | Scope | Verification Status |
| --- | --- | --- |
| **D1–D4** | Optical Precision 2.0 shell, Landing, Overview, Resume Analyzer, Job Discovery, Settings | Committed (`96d94c0`) + live verified |
| **JM-1 & JM-2** | Local hybrid backend engine + `/dashboard/job-matching` workspace | Preserved with **0.0 score drift** (`12/12` JM-1 golden parity scenarios) |
| **JM-3 (Stages 1–3)** | 378-job real tech catalog, ESCO/O\*NET skill + occupation + seniority intelligence, frontend JM-1/JM-3 toggle | Frozen Stage 2 & Stage 3 benchmarks verified |
| **JM-4 Phase 4A** | Security hardening (headers, `no-store` private cache control, rate limiting, sanitized logs/errors) | Verified via `test_security_hardening.py` + live HTTP QA |
| **JM-4 Phase 4B** | Single-pass ranking & deferred materialization (warm JM-3 hybrid `p50: 256.57ms -> 131.06ms`, `p95: 512.62ms -> 189.29ms` without `tracemalloc`) | `0.0` drift parity verified across 36 scenarios |
| **JM-4 Phase 4C** | Zero-skill (`0.78x`) & sparse 1–3 skill damping, spaced token normalization (`C ++`, `CI / CD`, `1 - 2 years`, `4 + years`), `Student Assistant` -> `intern`, `Solutions Architect` -> `senior`, OOS occupation `0.10` penalty, deterministic evidence ordering | Verified on new dev/val + read-only frozen Stage 2/3 |
| **JM-4 Phase 4D** | Frontend build, live HTTP security header verification (`next start` + `uvicorn`), keyboard/dialog UX & a11y fixes, doc sync | Passed (`96/96` backend tests, `tsc`/`lint`/`build` clean) |

---

## 3. Verified Quality, Performance & Regression Results

- **Backend Test Suite (`.\.venv\Scripts\python.exe -m unittest discover -s tests/backend -v`):** **`96/96` passed** (`0` failures, `0` errors)
- **Alembic Consistency (`Push-Location backend; ..\.venv\Scripts\python.exe -m alembic check; Pop-Location`):** `No new upgrade operations detected.`
- **Frontend Checks (`frontend/`):** `npx tsc --noEmit` (`0` errors), `npm run lint` (`0` errors/warnings), `npm run build` (`12/12` static routes built)
- **Live HTTP Header QA (`next start` + `uvicorn`):** Verified `200`/`401`/`404` status + `Content-Security-Policy` (no `'unsafe-eval'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store` / `Pragma: no-cache` on `/api/auth*`, `/api/resumes*`, `/api/matches*`. Temp QA user deleted and ports `3000`/`8000` verified closed afterward.
- **Phase 4C Independent Dev/Val (`tests/backend/jm4_phase4c_dev_val.json`):**
  - Skill extraction F1: `0.9143 -> 0.9444` (`R = 1.0000`)
  - Occupation accuracy: `24/28 (0.8571) -> 28/28 (1.0000)` | Seniority accuracy: `22/28 (0.7857) -> 28/28 (1.0000)` | Non-equivalence traps: `14/14`
  - `jm3_hybrid`: `NDCG@3 = 0.8458 -> 0.8678`, max OOS score `40.4 -> 18.7`, OOS top-3 intrusions `0`
  - `jm3_det`: `NDCG@3 = 0.8328 -> 0.8598`, Top-1 `0.8333 -> 0.9167`, OOS top-3 intrusions `2 -> 0` (max OOS `46.7 -> 11.5`), sparse-over-grade-3 `1 -> 0`
- **Single-Shot Read-Only Frozen Check (`tests/backend/eval_jm3_stage3.py`):**
  - Stage 2 External Holdout (`n=18`): `jm3_stage3_hybrid_full` `NDCG@3 = 0.8691`, `MRR = 1.0000`, `Top-1 = 1.0000` (`0` misses)
  - Stage 3 `test_stage3_independent_v3` (`36` real jobs × `30` queries): Occupation `35/36 (0.9722)`, Skill Combined F1 `0.8264`, Seniority jobs `31/36 (0.8611)` / resumes `27/30 (0.9000)`, `jm3_stage3_hybrid_full` `NDCG@3 = 0.7772`, `MRR = 0.9200`, `Top-1 = 0.8667`, Non-equivalence traps `14/14`

---

## 4. JM-1 vs JM-3 Release Recommendation

- **Keep `MATCHING_ENGINE_VERSION = "jm1"` as default** and expose **`engine_version=jm3` as selectable Beta** in `/dashboard/job-matching` and `/api/matching/*`:
  - **Why JM-3 stays Beta (not yet default cutover):** Despite large ranking gains over JM-1 (`0.7772` vs `0.5821` NDCG@3 and `97.2%` vs `75.0%` occupation accuracy on Stage 3), `test_stage3_independent_v3` still shows `7` hybrid / `12` deterministic out-of-scope top-3 intrusions and `1` senior-to-intern edge case on small pools. Keep JM-1 as the conservative, zero-regression default until an explicit cutover decision.

---

## 5. Known Limitations & Deferred Deployment Risks

1. **Client JWT Storage (`sessionStorage`):** Vulnerable to XSS compared to HttpOnly, SameSite cookies; migrate before public multi-user production launch.
2. **In-Memory Single-Process Rate Limiter:** `backend/app/core/rate_limit.py` stores counters per process; replace with Redis/shared store for multi-worker (`--workers > 1`) deployment.
3. **Out-of-Scope Top-3 Intrusions & Senior-to-Intern Edge Case:** Frozen Stage 3 benchmark retains `7` hybrid (`12` deterministic) OOS top-3 intrusions (where low-relevance queries match zero-skill OOS semantic/BM25 residuals) and `1` senior-to-intern top-3 edge case when `< 3` non-intern in-domain jobs exist.
4. **Hybrid CPU Memory Footprint (`~929 MB` RSS):** Loading PyTorch CPU + `all-MiniLM-L6-v2` occupies ~929 MB RSS per worker; size container RAM accordingly or deploy with `MATCHING_SEMANTIC_ENABLED=false` on constrained hosts.
5. **Resume Analyzer Taxonomy Sync Deferred:** `backend/app/services/resume_analyzer.py` still uses its pre-JM-3 extraction logic.
6. **Chrome Live Browser Session:** Chrome CDP port `9222` was inactive during Phase 4D header QA (prior browser screenshots cover D1–D4, JM-2, and JM-3 Stage 3; live HTTP header & `next start` checks ran in Phase 4D).

---

## 6. Startup Commands & Next Steps (Deployment)

```powershell
# Backend (from backend/)
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend dev or production server (from frontend/)
npm run dev
# or after npm run build:
npm run start -- --hostname 127.0.0.1 --port 3000
```

**Immediate Next Steps:**
1. Review `git status -s` and create a clean release commit on `main`.
2. Prepare deployment infrastructure: managed PostgreSQL, production `.env` secrets (`ENVIRONMENT=production`, strict `JWT_SECRET_KEY`, `CORS_ORIGINS`, `NEXT_PUBLIC_API_BASE_URL`), worker memory sizing (`>= 1.5 GB` RAM per semantic-enabled worker), and follow-up hardening for HttpOnly auth cookies + Redis rate limiting.
