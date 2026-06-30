# Career-Ops — Integrated Monorepo

Full-stack AI-powered job auto-apply platform.

```
career-ops/
├── frontend/    React 19 + Vite + TailwindCSS v4
└── backend/     FastAPI + SQLAlchemy + PostgreSQL
```

---

## Quick Start

### 1 — Prerequisites

| Tool | Version |
|------|---------|
| Node.js | ≥ 20 |
| Python | ≥ 3.11 |
| PostgreSQL | ≥ 15 |

### 2 — Backend

```bash
cd backend

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — at minimum set DATABASE_URL, OPENAI_API_KEY, BROWSER_USE_API_KEY

# Run database migrations
alembic upgrade head

# Start the server  (http://localhost:8000)
./run.sh
# or: uvicorn main:app --reload --port 8000
```

Interactive API docs → http://localhost:8000/docs

### 3 — Frontend

```bash
cd frontend

# Install dependencies
npm install

# Configure environment
cp .env.example .env
# Default VITE_API_BASE_URL=http://localhost:8000 — change only for production

# Start the dev server  (http://localhost:5173)
npm run dev
```

---

## Architecture

```
Browser (localhost:5173)
  │
  │  /api/*  ─── Vite dev proxy ──► FastAPI (localhost:8000)
  │  /storage/*                        │
  │                                    ├─ /api/jobs/search
  │                                    ├─ /api/profile/{id}
  │                                    ├─ /api/resume/upload
  │                                    ├─ /api/apply/start
  │                                    └─ /api/apply/status/{id}
  │                                         │
  │                                         ▼
  │                                    PostgreSQL
  │                                    + Browser-Use Cloud
  │                                    + OpenAI / Anthropic
  │
  └── React Query cache (in-memory)
```

### Key Integration Points

| Frontend file | Backend endpoint | Notes |
|---|---|---|
| `src/api/jobs.ts` | `GET /api/jobs/search` | Paginated job search |
| `src/api/profile.ts` | `POST/GET/PUT /api/profile/{id}` | Flat backend schema; nested in UI |
| `src/api/resume.ts` | `POST /api/resume/upload` | multipart/form-data with profile_id |
| `src/api/apply.ts` | `POST /api/apply/start` | Returns application_id |
| `src/api/apply.ts` | `GET /api/apply/status/{id}` | Polled every 4s while pending |
| `src/api/apply.ts` | `GET /api/apply/history/{profile_id}` | Application history list |

### Profile ID Strategy

The backend assigns an integer `id` to each profile row.  The frontend
persists this in `localStorage` via `useProfileId()` hook after the first
`POST /api/profile`.  Pass `profileId` to every hook that needs it
(resume upload, apply, history).

### CORS

During development the Vite proxy (`/api → localhost:8000`) handles CORS
transparently.  In production add your frontend domain to `FRONTEND_ORIGIN`
in `.env` and the backend's `CORSMiddleware` will allow it.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | ✅ | PostgreSQL DSN |
| `OPENAI_API_KEY` | ✅ | For embeddings and LLM |
| `BROWSER_USE_API_KEY` | ✅ | Browser-Use Cloud |
| `ANTHROPIC_API_KEY` | ☑ | Optional LLM fallback |
| `FRONTEND_ORIGIN` | ☑ | Production frontend URL (CORS) |
| `RESUME_USE_GDRIVE` | ☑ | Store resumes in Google Drive |
| `RESUME_USE_S3` | ☑ | Store resumes in S3-compatible store |
| `APP_DEBUG` | ☑ | Enable FastAPI debug mode |

### Frontend (`frontend/.env`)

| Variable | Default | Description |
|----------|---------|-------------|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL |
| `VITE_APP_ENV` | `development` | `development` / `production` / `test` |
| `VITE_APP_NAME` | `Career-Ops` | Browser tab title |

---

## Folder Structure

```
career-ops/
│
├── backend/
│   ├── main.py                         ← Patched entry point (CORS added)
│   ├── run.sh
│   ├── requirements.txt
│   ├── .env.example
│   └── career_ops_backend/
│       ├── api/
│       │   ├── routes/
│       │   │   ├── jobs.py             GET /api/jobs/search
│       │   │   ├── profile.py          CRUD /api/profile
│       │   │   ├── resume.py           /api/resume/upload|{id}
│       │   │   ├── apply.py            /api/apply/*
│       │   │   ├── admin.py            /api/admin/sync
│       │   │   └── health.py           / and /health
│       │   └── dependencies/
│       ├── config.py                   Pydantic settings (+ frontend_origin)
│       ├── database/                   SQLAlchemy models + Alembic migrations
│       ├── schemas/                    Pydantic request/response models
│       ├── services/                   Business logic
│       ├── scraper/                    Job scraping workers
│       ├── auto_apply/                 Browser-Use + RAG pipeline
│       └── storage/                    Resume file storage adapters
│
└── frontend/
    ├── vite.config.ts                  ← Proxy /api → localhost:8000
    ├── .env.example
    ├── run.sh
    └── src/
        ├── api/
        │   ├── axios.ts                Axios instance (baseURL, interceptors)
        │   ├── jobs.ts                 jobsApi  (searchJobs)
        │   ├── profile.ts              profileApi (CRUD)
        │   ├── resume.ts               resumeApi (upload/get/delete)
        │   └── apply.ts                applyApi  (start/status/history/details)
        ├── config/
        │   ├── env.ts                  Validated env vars (default port 8000)
        │   └── constants.ts
        ├── hooks/
        │   └── useProfileId.ts         Persist integer profile_id in localStorage
        ├── features/
        │   ├── profile/
        │   │   └── services/
        │   │       └── profileService.ts  useCreateProfile / useUpdateProfile
        │   ├── resume/
        │   │   └── resumeService.ts    useUploadResume / useResumeQuery
        │   ├── queue/
        │   │   └── applyService.ts     useStartApply / useApplyStatus (polling)
        │   └── search/
        │       └── services/
        │           └── jobsService.ts  useJobSearchQuery
        ├── store/                      Zustand stores
        ├── components/
        ├── layouts/
        ├── pages/
        └── types/
```
