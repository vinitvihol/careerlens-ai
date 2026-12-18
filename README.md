# CareerLens AI

**Your career. Seen differently.**

CareerLens AI is a full-stack career intelligence platform combining **Next.js 16**, **FastAPI**, **PostgreSQL 18**, and a **100% local, explainable CPU hybrid job-matching engine** — built without paid LLM inference APIs or opaque "ATS score" claims.

---

## Key Capabilities

- **Resume Intelligence (`/dashboard/resume-analyzer`):** Authenticated PDF ingestion with PyMuPDF multi-page extraction, magic-byte/page/size validation, owner-scoped isolation, scanned-PDF detection, and structured schema parsing.
- **Job Discovery (`/dashboard/job-discovery`):** Full-text search, multi-facet filtering, sorting, and attribution-preserving browsing across **378 real technology job listings** stored in PostgreSQL (sourced from Remotive, Jobicy, and Himalayas).
- **Explainable Hybrid Job Matching (`/dashboard/job-matching`):** Combines deterministic skill canonicalization, Okapi BM25 lexical scoring (`bm25s`), local CPU dense embeddings (`sentence-transformers/all-MiniLM-L6-v2`), ESCO v1.2.1 / O\*NET occupational family classification, and evidence-grounded seniority alignment — with instant **JM-1 (Default)** / **JM-3 (Stage 3 Beta)** switching and automatic deterministic fallback.
- **Optical Precision 2.0 UI:** Custom dark (*Obsidian Precision*) and light (*Editorial Ivory*) design system with accessible ARIA controls, `prefers-reduced-motion` support, mobile detail sheets, and responsive layouts.
- **Security Hardening:** Argon2 password hashing, HS256 JWT verification, per-IP rate limiting, sanitized validation responses, production CSP (`'unsafe-eval'` stripped), and `Cache-Control: no-store` enforced across all private user endpoints.

---

## Matching Engine Evaluation (`JM-1` vs `JM-3 Stage 3 Beta`)

`MATCHING_ENGINE_VERSION` defaults conservatively to **`"jm1"`**, with **`engine_version=jm3`** selectable via UI toggle and API query parameter. All benchmarks below are frozen holdout evaluations (`0` model fine-tuning, `0` rule leakage onto frozen test sets).

### Frozen Stage 3 Independent Benchmark (`36` Untouched Companies × `30` Candidate Profiles)

| Metric | JM-1 Hybrid (Default) | JM-3 Stage 3 Hybrid (Beta) | JM-3 Stage 3 Deterministic (`no-semantic`) |
| :--- | :---: | :---: | :---: |
| **NDCG@3** | `0.5821` | **`0.7772`** | `0.7669` |
| **MRR** | `0.7687` | **`0.9200`** | `0.8900` |
| **Top-1 Hit Rate** | `0.6333` | **`0.8667`** | `0.8000` |
| **Skill Combined F1** | `0.4574` | **`0.8264`** | `0.8264` |
| **Occupation Classification Acc.** | `75.00%` (`27/36`) | **`97.22%`** (`35/36`) | **`97.22%`** (`35/36`) |
| **Seniority Acc. (Jobs / Resumes)** | `—` | **`86.11%` / `90.00%`** | **`86.11%` / `90.00%`** |
| **Non-Equivalence Traps Passed** | `14 / 14` | **`14 / 14`** | **`14 / 14`** |
| **Difficult Negative Rejection** | `0.9333` | **`0.9444`** | `0.9333` |
| **Out-of-Scope Top-3 Intrusions** | `0` | `7` | `12` |
| **Senior-to-Intern Top-3 Inversions** | `4` | **`1`** | **`1`** |

- **Frozen Stage 2 External Holdout (`n = 18` queries):** `JM-3 Stage 3 Hybrid` reaches **`NDCG@3 = 0.8691`**, **`MRR = 1.0000`**, **`Top-1 = 1.0000`** (`0` misses) vs. `JM-1 Hybrid` (`NDCG@3 = 0.5702`, `MRR = 0.7037`, `Top-1 = 0.5000`).
- **Strict Non-Equivalence Enforcement (`14/14`):** `Java` ≠ `JavaScript`, `React` ≠ `React Native`, `C` ≠ `C++` ≠ `C#`, `Go` ≠ `Google Cloud`, `PostgreSQL` ≠ `MongoDB`, etc. Related skills appear only as non-scoring advisory context.

---

## Performance & Latency Wins (Phase 4B Optimization)

Optimizing single-pass catalog scoring, PostgreSQL column projection, deferred Pydantic materialization (only for the paginated slice), and bounded LRU public-job embedding caching — **with verified `0.0` score drift parity across `36` golden API scenarios**:

- **Warm JM-3 Hybrid `p50` Latency:** `256.57 ms` → **`131.06 ms`** (`-48.9%`)
- **Warm JM-3 Hybrid `p95` Latency:** `512.62 ms` → **`189.29 ms`** (`-63.1%`)
- **Zero-Blocking Startup:** `torch`, `sentence_transformers`, and `bm25s` are lazy-loaded on demand (`semantic_state: "not_loaded"` at boot), preserving fast FastAPI startup and clean deterministic fallback when embeddings are disabled or unavailable.

---

## Architecture & Repository Layout

```text
careerlens-ai/
├── frontend/                     # Next.js 16 (App Router, React 19, TypeScript, Tailwind CSS v4)
│   ├── next.config.ts            # Security headers & environment-aware CSP
│   └── src/
│       ├── app/                  # Public landing + /dashboard/* workspace routes
│       ├── components/           # Optical Precision 2.0 shell, Resume Analyzer, Job Discovery, Job Matching
│       ├── hooks/                # Session auth & backend health hooks
│       ├── lib/                  # Typed Fetch/XHR API client & env helpers
│       └── types/                # Shared TypeScript API contracts
├── backend/                      # FastAPI + SQLAlchemy 2.x + Alembic + PostgreSQL 18
│   ├── alembic/                  # Versioned database migrations
│   └── app/
│       ├── api/routes/           # /api/health, /api/auth/*, /api/resumes/*, /api/jobs/*, /api/matching/*, /api/matches*
│       ├── core/                 # Config, JWT/Argon2 security, in-memory rate limiter
│       ├── db/                   # SQLAlchemy engine & DeclarativeBase
│       ├── models/               # User, Resume, Job, Application ORM models
│       ├── schemas/              # Pydantic v2 response contracts
│       └── services/
│           ├── matching/         # Skill v1/v2.2, ESCO/O*NET occupation, seniority, BM25S, CPU MiniLM, scorer
│           ├── auth_service.py
│           ├── job_ingestion_service.py
│           ├── pdf_extractor.py
│           └── resume_service.py
├── scripts/                      # Job ingestion, benchmark builders, performance profiler
└── tests/backend/                # 96 automated unit/integration tests + reproducible evaluation harnesses
```

### API Surface (`/api` prefix)

- **Health:** `GET /api/health` (live PostgreSQL `SELECT 1` check)
- **Authentication:** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- **Resumes (User-Scoped):** `POST /api/resumes/upload`, `GET /api/resumes`, `GET /api/resumes/{id}`, `GET /api/resumes/{id}/analysis`, `DELETE /api/resumes/{id}`
- **Job Discovery:** `GET /api/jobs`, `GET /api/jobs/search`, `GET /api/jobs/{id}`
- **Job Matching:** `GET /api/matching/health`, `GET /api/matches`, `GET /api/matches/{job_id}` *(supports `engine_version=jm1|jm3` & `include_semantic=true|false`)*

---

## Local Setup & Verification (Windows PowerShell)

### Prerequisites
- **Python 3.12+** (`.venv/`)
- **Node.js 20+** and **npm**
- **PostgreSQL 18** (local database `careerlens_ai`)

### 1. Environment Configuration
1. Copy `.env.example` to `.env` at the repo root and set PostgreSQL credentials plus a strong `JWT_SECRET_KEY`.
2. Copy `frontend/.env.example` to `frontend/.env.local` (`NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`).

### 2. Install & Migrate
```powershell
# Backend dependencies (install CPU-only torch separately if needed)
.\.venv\Scripts\pip.exe install -r backend\requirements.txt

# Apply migrations
Push-Location backend; ..\.venv\Scripts\python.exe -m alembic upgrade head; Pop-Location

# Frontend dependencies
Push-Location frontend; npm install; Pop-Location
```

### 3. Run Locally
```powershell
# Terminal 1 — Backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend
Push-Location frontend; npm run dev; Pop-Location
```

### 4. Verification Suite
```powershell
# Backend tests (96/96 passing)
.\.venv\Scripts\python.exe -m unittest discover -s tests/backend -v

# Migration consistency check
Push-Location backend; ..\.venv\Scripts\python.exe -m alembic check; Pop-Location

# Frontend typecheck, lint & production build
Push-Location frontend; npx tsc --noEmit; npm run lint; npm run build; Pop-Location
```

---

## Honest Known Limitations & Deferred Work

- **Client JWT Transport (`sessionStorage`):** Bearer tokens currently use browser `sessionStorage` for local development; migrate to `HttpOnly; SameSite` cookies before multi-user production deployment.
- **Single-Process Rate Limiter:** [rate_limit.py](backend/app/core/rate_limit.py) stores buckets in process memory; replace with Redis when running multiple Uvicorn workers.
- **JM-3 Stage 3 Edge Cases:** Frozen `test_stage3_independent_v3` still shows `7` hybrid (`12` deterministic) out-of-scope top-3 intrusions on low-relevance multi-family queries and `1` senior-to-intern top-3 inversion when fewer than 3 non-intern in-domain jobs exist; `JM-1` remains default until addressed.
- **Hybrid Worker Memory Footprint:** Loading PyTorch CPU + `all-MiniLM-L6-v2` occupies **`~929 MB` RSS** per worker process (set `MATCHING_SEMANTIC_ENABLED=false` on constrained environments to run lightweight deterministic matching).
- **Resume Analyzer Taxonomy Sync:** Resume Analyzer (`resume_analyzer.py`) uses the pre-JM-3 extraction pipeline; taxonomy `v2.2` synchronization is scoped separately.
- **Planned Roadmap Modules:** `Skill Gap Analysis`, `Applications`, and `Analytics` routes are scaffolded and clearly labelled `Planned`.
