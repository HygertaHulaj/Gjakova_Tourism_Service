# StackNova Tourism — Digital Service for Local Tourism

A browser-based tourism platform for the **Municipality of Gjakova**. Visitors discover verified tourist sites on a map, scan site QR codes, explore a 3D landmark and plan a visit; municipal staff manage the content through an admin dashboard. Albanian and English.

> **Status: Phase 14 (production deployment with Docker: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)); Phase 13 (optional AI descriptions of walking plans; the plan stays deterministic) and Phase 12 (visitor assistant answering only from verified content: [docs/ASSISTANT.md](docs/ASSISTANT.md); AI layer: [docs/AI.md](docs/AI.md)).** Visitors can ask questions, plan a walking visit from their available time, interests and opening hours (no AI involved), browse, search, open place pages, view a landmark in 3D (placeholder model for now, [docs/3D.md](docs/3D.md)), use an interactive map with a list alternative, and scan location QR codes (`/q/<code>`). Staff can create, edit, translate, photograph and publish places through a four-eyes review workflow ([docs/API.md](docs/API.md), [docs/MAPS.md](docs/MAPS.md), [docs/SECURITY.md](docs/SECURITY.md), [docs/DESIGN.md](docs/DESIGN.md)). See [docs/IMPLEMENTATION_PROGRESS.md](docs/IMPLEMENTATION_PROGRESS.md).

## Stack

| Layer | Technology |
|---|---|
| Frontend | Vue 3, TypeScript, Vite, Tailwind CSS 4, Pinia, Vue Router, vue-i18n, Axios |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async, asyncpg), Alembic |
| Database | PostgreSQL 16 (pgvector image; the extension is only enabled if needed) |
| Infrastructure | Docker Compose, unprivileged nginx, PostgreSQL 16; production guide: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |

Architecture decisions: [docs/ARCHITECTURE_DECISIONS.md](docs/ARCHITECTURE_DECISIONS.md). Phase 0 review: [docs/PHASE_0_ARCHITECTURE_REVIEW.md](docs/PHASE_0_ARCHITECTURE_REVIEW.md).

## Repository layout

```
backend/          FastAPI app (app/api/v1, core, models, schemas, repositories, services, ai), tests, alembic
frontend/         Vue SPA (src/components, views, layouts, router, stores, services, composables, types, i18n)
infrastructure/   nginx, database role, backup/restore and operations scripts (docs/DEPLOYMENT.md)
scripts/          developer scripts (check.sh runs every quality gate)
docs/             progress log, architecture decisions, guides
```

## Prerequisites

Python 3.12, Node.js 22 or newer, Docker Desktop (for PostgreSQL), Git.

## Local development

Ports: frontend **5180**, backend **8010**, PostgreSQL **127.0.0.1:5435**.

### 1. Environment files

```bash
cp .env.example .env                    # then set POSTGRES_PASSWORD
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env  # optional
```

### 2. Database

```bash
docker compose up -d db
```

In `backend/.env`, set `DATABASE_URL` using the `POSTGRES_PASSWORD` from the root `.env`. After installing the backend (step 3), create the schema and the demo data:

```bash
cd backend
python -m alembic upgrade head
python -m app.seed.demo        # invented "[DEMO]" places only; --reset removes them
```

Tests create and migrate their own `stacknova_test` database automatically.

Create the first staff administrator (you will be asked for a temporary password and must change it at first sign-in):

```bash
python -m app.scripts.create_admin --email you@example.org --name "Your Name"
```

After restoring a backup or importing data directly: `python -m app.scripts.reindex_knowledge` (the assistant's search index).

Optional: import measured walking times for the planner (otherwise it estimates them; format in [docs/API.md](docs/API.md#trip-planner-phase-10)):

```bash
python -m app.scripts.import_travel_times walking.csv --source "Who measured it, when" --dry-run
```

For local HTTP development, keep `COOKIE_SECURE=false` in `backend/.env` (staging and production refuse it).

### 3. Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows (Git Bash: source .venv/Scripts/activate); macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8010
```

- Health: http://127.0.0.1:8010/api/v1/health
- API docs: http://127.0.0.1:8010/api/docs (disabled when `ENVIRONMENT=production`)

### 4. Frontend

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5180. Vite proxies `/api` to the backend, so the browser stays on one origin.

## Quality checks

```bash
bash scripts/check.sh
```

| Check | Backend | Frontend |
|---|---|---|
| Lint | `ruff check .` | `npm run lint` (ESLint + vue + typescript-eslint) |
| Format | `ruff format --check .` | `npm run format:check` (Prettier) |
| Types | `mypy app` | `npm run type-check` (vue-tsc) |
| Tests | `pytest` | `npm test` (Vitest) |

Git hooks (secret scanning with gitleaks + ruff): `pre-commit install` from the activated backend venv.

## Ground rules

- No secrets in git. Only `*.env.example` templates are committed, with blank secret values.
- Database changes only through Alembic migrations.
- No unverified tourism information: development data is clearly marked as demo data.
- Public endpoints expose only approved, published content.
