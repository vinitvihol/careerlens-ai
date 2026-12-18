<div align="center">

# CareerLens AI

**Your career. Seen differently.**

*Explainable hybrid job matching, structured PDF resume intelligence, and automated tech catalog curation — without opaque "ATS scores" or paid LLM inference.*

[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-2563EB?style=for-the-badge&logo=vercel&logoColor=white)](https://careerlens-ai-ashy.vercel.app)
[![Next.js 16](https://img.shields.io/badge/Next.js_16-App_Router-000000?style=flat-square&logo=nextdotjs)](frontend/package.json)
[![React 19](https://img.shields.io/badge/React-19.3-20232A?style=flat-square&logo=react&logoColor=61DAFB)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?style=flat-square&logo=fastapi&logoColor=white)](backend/app/main.py)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](backend/requirements.txt)
[![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-316192?style=flat-square&logo=postgresql&logoColor=white)](backend/app/db/session.py)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](frontend/src/app/globals.css)
[![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-Daily_Refresh-2088FF?style=flat-square&logo=githubactions&logoColor=white)](.github/workflows/refresh_jobs.yml)

> **[Launch Live Demo → careerlens-ai-ashy.vercel.app](https://careerlens-ai-ashy.vercel.app)**  
> *Note: Hosted on free-tier infrastructure — the backend service may take 30–50 seconds to wake from sleep on the first request.*

</div>

---

## Why CareerLens AI

1. **Zero black-box matching:** Every candidate-to-job ranking decomposes into explicit skill coverage, BM25 lexical relevance, semantic similarity, ESCO/O\*NET occupational family fit, and evidence-grounded seniority alignment — with uncertainty warnings instead of invented "hiring probabilities."
2. **Engineered for constrained production & full local ML:** Runs deterministically in 512 MB cloud containers (`backend/requirements-render.txt`) via Skill + BM25S + ESCO/O\*NET rules, while scaling locally to full CPU dense embeddings (`all-MiniLM-L6-v2`) with graceful degraded fallback.
3. **Disciplined ML evaluation:** Tested on frozen, company-isolated external benchmarks (`36` untouched companies × `30` queries and `18` holdout queries) with strict anti-leakage hygiene and verified `0.000` regression drift on the conservative `JM-1` default.

---

## Core Capabilities Built Today

- **Resume Analyzer (`/dashboard/resume-analyzer`):** Authenticated PDF ingestion with magic-byte, page-count, and size checks (`5 MB` / `30 pages`), multi-page PyMuPDF extraction, scanned/image-only detection, owner-scoped isolation (`404` on cross-user access), and structured field parsing.
- **Job Discovery (`/dashboard/job-discovery`):** Full-text search, multi-facet filtering, sorting, and source-attributed browsing over real tech postings in PostgreSQL (sourced from Jobicy, Himalayas, and Remotive; **378 live listings** seeded locally).
- **Hybrid Job Matching (`/dashboard/job-matching`):** Live switcher between **JM-1 (Default)** and **JM-3 (Stage 3 Beta)** engines, completed-resume selector, deterministic toggle (`include_semantic=false`), matched/missing/advisory-related skill breakdown, occupational & seniority rationales, and responsive desktop/mobile dossiers.
- **Security Hardening:** Argon2 password hashing, HS256 JWT verification, per-IP in-memory rate limiting, environment-aware CSP (`'unsafe-eval'` stripped in `next start`), security headers (`X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`), and `Cache-Control: no-store` on `/api/auth`, `/api/resumes`, and `/api/matches`.
- **Optical Precision 2.0 UI:** Custom *Obsidian Precision* (dark) and *Editorial Ivory* (light) themes, keyboard-accessible controls (`tablist`/`radiogroup`/modal sheets), and full `prefers-reduced-motion` compliance.

---

## System Architecture

```mermaid
flowchart LR
    User["Recruiter / Job Seeker Browser"] --> Web["Next.js 16 App (Vercel)"]
    Web -->|"REST + Bearer JWT"| API["FastAPI Backend (Docker / Lite Mode)"]
    API -->|"SQLAlchemy 2 + psycopg 3"| DB[("Neon / Postgres 18 Catalog")]
    GHA["GitHub Actions Cron (03:17 UTC Daily)"] -->|"Fetch, Dedup & Safe Prune"| DB
    Src["Jobicy, Himalayas & Remotive APIs"] -->|"Retry & Per-Source Isolation"| GHA
    Local["Local Full-Hybrid Mode (Windows .venv)"] -.->|"Lazy CPU PyTorch + MiniLM-L6-v2"| API
```

---

## Verified Engineering Proof

`MATCHING_ENGINE_VERSION` remains **`"jm1"`** by default for conservative parity, with **`engine_version=jm3`** selectable in the UI and API. All metrics below come from frozen holdout evaluations with zero fine-tuning and zero rule leakage onto frozen test splits.

### 1. Frozen Stage 3 Evaluation (`36` Untouched Companies × `30` Queries) & Stage 2 Holdout

| Metric | JM-1 Hybrid (Default) | JM-3 Stage 3 Hybrid (Beta) | JM-3 Stage 3 Deterministic (`no-semantic`) |
| :--- | :---: | :---: | :---: |
| **NDCG@3 (Stage 3)** | `0.5821` | **`0.7772`** | `0.7669` |
| **MRR (Stage 3)** | `0.7687` | **`0.9200`** | `0.8900` |
| **Top-1 Hit Rate (Stage 3)** | `0.6333` | **`0.8667`** | `0.8000` |
| **Skill Combined F1** | `0.4574` | **`0.8264`** | `0.8264` |
| **Occupation Classification Acc.** | `75.00%` (`27/36`) | **`97.22%`** (`35/36`) | **`97.22%`** (`35/36`) |
| **Seniority Acc. (Jobs / Resumes)** | `—` | **`86.11%` / `90.00%`** | **`86.11%` / `90.00%`** |
| **Non-Equivalence Traps Passed** | `14 / 14` | **`14 / 14`** | **`14 / 14`** |
| **Difficult Negative Rejection** | `0.9333` | **`0.9444`** | `0.9333` |
| **Out-of-Scope Top-3 Intrusions** | `0` | `7` | `12` |
| **Senior-to-Intern Top-3 Inversions** | `4` | **`1`** | **`1`** |
| **Stage 2 External Holdout (`n=18`) NDCG@3** | `0.5702` | **`0.8691`** (`MRR 1.0`) | `—` |

*Strict non-equivalence pairs (`14/14`): `Java` ≠ `JavaScript`, `React` ≠ `React Native`, `C` ≠ `C++` ≠ `C#`, `Go` ≠ `Google Cloud`, `PostgreSQL` ≠ `MongoDB`, etc.*

### 2. Phase 4B Latency Optimization & Regression Parity

Single-pass catalog ranking, SQLAlchemy column projection, deferred Pydantic serialization, and bounded public-job embedding caching delivered significant speedups with **`0.000` score drift** verified across `36` golden API scenarios:

| Optimization Metric | Before Phase 4B | After Phase 4B | Improvement |
| :--- | :---: | :---: | :---: |
| **Warm JM-3 Hybrid `p50` Latency** | `256.57 ms` | **`131.06 ms`** | **`-48.9%`** |
| **Warm JM-3 Hybrid `p95` Latency** | `512.62 ms` | **`189.29 ms`** | **`-63.1%`** |
| **Golden API Parity Drift (`JM-1` & `JM-3`)** | `—` | **`0.000` drift** | Verified across `36` scenarios |
| **Automated Backend Regression Suite** | `—` | **`103 / 103` OK** | `alembic check` clean |

---

## Screenshots & Visual Architecture

UI screenshots are not currently checked into the repository; place captured desktop/mobile dark and light PNGs in `docs/screenshots/` to embed them cleanly here.

---

## Repository Structure

```text
careerlens-ai/
├── .github/workflows/refresh_jobs.yml     # Daily 03:17 UTC job ingestion & safe pruning cron
├── Dockerfile                             # Minimal Python 3.12-slim backend container (lite deps)
├── backend/
│   ├── alembic/                           # Versioned PostgreSQL migrations
│   ├── app/
│   │   ├── api/routes/                    # health, auth, resumes, jobs, matching
│   │   ├── core/                          # Settings, JWT/Argon2, rate_limit.py
│   │   ├── db/ & models/                  # SQLAlchemy 2.x User, Resume, Job, Application models
│   │   └── services/matching/             # Skill v1/v2.2, ESCO/O*NET occupation, seniority, BM25S, MiniLM
│   ├── requirements.txt                   # Full local runtime (incl. sentence-transformers / MiniLM)
│   └── requirements-render.txt            # Lite cloud runtime (excludes PyTorch / sentence-transformers)
├── frontend/
│   ├── next.config.ts                     # Security headers & environment-aware CSP
│   └── src/                               # Next.js 16 App Router, Optical Precision 2.0 components
├── scripts/
│   ├── ingest_jobs.py                     # Resilient multi-source ingestion CLI + application-safe pruning
│   └── requirements-ingest.txt            # Minimal ingestion-only deps for GitHub Actions
└── tests/backend/                         # 103 automated unit & PostgreSQL integration tests + frozen evals
```

---

## Quick Start (Windows PowerShell)

### 1. Environment Variables
- Root backend config: copy [`.env.example`](.env.example) to `.env` (`DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS`, `MATCHING_SEMANTIC_ENABLED`).
- Frontend config: copy [`frontend/.env.example`](frontend/.env.example) to `frontend/.env.local` (`NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`).

### 2. Install, Migrate & Seed Real Jobs
```powershell
# Backend (.venv already active or invoked directly; install CPU torch first for local MiniLM)
.\.venv\Scripts\pip.exe install -r backend\requirements.txt

# Database schema migrations
Push-Location backend; ..\.venv\Scripts\python.exe -m alembic upgrade head; Pop-Location

# Optional: populate PostgreSQL from Jobicy, Himalayas & Remotive
.\.venv\Scripts\python.exe scripts/ingest_jobs.py --jm3-stage1

# Frontend dependencies
Push-Location frontend; npm install; Pop-Location
```

### 3. Run Locally
```powershell
# Terminal 1 — FastAPI API
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2 — Next.js App
Push-Location frontend; npm run dev; Pop-Location
```

### 4. Verification Suite
```powershell
# Full backend unit & PostgreSQL integration suite (103/103 tests)
.\.venv\Scripts\python.exe -m unittest discover -s tests/backend -v

# Migration consistency check
Push-Location backend; ..\.venv\Scripts\python.exe -m alembic check; Pop-Location

# Frontend TypeScript, ESLint & production build
Push-Location frontend; npx tsc --noEmit; npm run lint; npm run build; Pop-Location
```

---

## Honest Known Limitations & v2 Roadmap

### Known Limitations
- **Cloud Lite Runtime (`512 MB` RAM):** Deployed containers using [`Dockerfile`](Dockerfile) + [`backend/requirements-render.txt`](backend/requirements-render.txt) exclude PyTorch/`sentence-transformers` (`MATCHING_SEMANTIC_ENABLED=false`) because full CPU hybrid inference uses `~929 MB` RSS per worker.
- **Relevance Estimate vs. ATS Score:** Matching scores are transparent similarity/evidence estimates grounded in extracted skills and descriptions — never ATS pass probabilities.
- **Client Auth Storage:** JWT tokens currently use browser `sessionStorage`; `HttpOnly; SameSite` cookie auth is planned for production hardening.
- **Single-Process Rate Limiter:** [`backend/app/core/rate_limit.py`](backend/app/core/rate_limit.py) uses in-memory buckets and needs Redis before scaling beyond one Uvicorn worker.
- **JM-3 Stage 3 Remaining Edge Cases:** Frozen Stage 3 testing retains `7` hybrid (`12` deterministic) out-of-scope top-3 intrusions and `1` senior-to-intern top-3 inversion on small pools (`JM-1` remains default until addressed).
- **Resume Analyzer Taxonomy Sync:** Resume parsing currently uses pre-JM-3 extraction rules; taxonomy `v2.2` synchronization is scoped separately.

### v2 Roadmap (Currently Labelled `Planned` in App)
- `Skill Gap Analysis` (`/dashboard/skill-gap-analysis`)
- `Applications` tracker (`/dashboard/applications` backed by the existing `Application` SQLAlchemy model)
- `Analytics` dashboard (`/dashboard/analytics`)
- `HttpOnly` cookie sessions + Redis distributed rate limiting

---

## Project Documentation

- Handover & Release-Readiness Summary: [`PROJECT_HANDOVER.md`](PROJECT_HANDOVER.md)
- Development Guide: [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md)
- Repository Agent & Engineering Invariants: [`AGENTS.md`](AGENTS.md) · [`CLAUDE.md`](CLAUDE.md)
- License: [`LICENSE`](LICENSE)
