# 🎵 Ghana Royalty Tracker

**Airplay & royalty tracking for Ghanaian music.** Track where Ghanaian songs are
played across **radio** (via audio fingerprinting) and **streaming platforms**
(Spotify / Audiomack / Boomplay play-counts), match every play to the correct
artist → rights-holder(s) with confidence scoring and a manual-review queue, and
surface the **royalties owed** — with exportable statements for GHAMRO or direct
negotiation.

Built to attack the unsolved royalty-dispute problem in African music: opaque
airplay data and contested splits mean artists rarely get paid what they're owed.

---

## Architecture

```
                 ┌──────────────────────────────────────────────┐
   Radio  ─────► │  Recorder worker: ffmpeg snippet → fpcalc     │
   streams       │  fingerprint ──► POST /ingest/radio           │
                 └──────────────────────────────────────────────┘
                                     │
   Spotify /     ┌──────────────────────────────────────────────┐
   Audiomack ──► │  Streaming poller: play-counts                │
   Boomplay      │  ──► POST /ingest/stream                      │
                 └──────────────────────────────────────────────┘
                                     │
              ┌──────────────────────▼───────────────────────┐
              │  FastAPI  (single ingest pipeline)            │
              │  1. create Play                               │
              │  2. Matching engine  (fingerprint + fuzzy)    │
              │       ├─ auto_matched  ──► accrue royalties   │
              │       ├─ needs_review  ──► Review Queue        │
              │       └─ unmatched     ──► Review Queue        │
              │  3. Royalty ledger  (split % per rights-holder)│
              └──────────────────────┬───────────────────────┘
                                     │
          Postgres (Supabase) ◄──────┼──────► Redis (Celery queues + cache)
                                     │
              ┌──────────────────────▼───────────────────────┐
              │  Next.js dashboard: KPIs, trends, top tracks, │
              │  review queue, CSV export (GHAMRO-ready)       │
              └──────────────────────────────────────────────┘
```

**Stack:** Next.js 15 + React 19 · FastAPI · SQLAlchemy 2 (async + sync) ·
Alembic · Celery + Redis · Postgres/Supabase · Chromaprint (AcoustID) ·
Docker Compose · GitHub Actions.

See [`CLAUDE.md`](./CLAUDE.md) for a deeper tour of the play lifecycle and the
key invariants (sync vs async DB, split rules, payable statuses, role scoping).

---

## Quick start (Docker)

```bash
cp .env.example .env         # set SECRET_KEY at minimum
docker compose up --build
```

- API + OpenAPI docs → http://localhost:8000/docs
- Frontend → http://localhost:3000
- Demo data seeds automatically (`SEED_ON_START=true`). Log in with
  **admin@royalty.local / admin-pass-123**.

The stack runs 5 services: `db` (Postgres), `redis`, `api`, `worker` (Celery),
`beat` (scheduler), and `frontend`.

## Local development (no Docker)

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# needs a Postgres + Redis running locally, and ffmpeg + fpcalc for fingerprinting
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload

# Workers (separate shells)
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat  --loglevel=info

# Frontend
cd frontend && npm install && npm run dev
```

Install the fingerprinting binaries:
- macOS: `brew install ffmpeg chromaprint`
- Debian/Ubuntu: `apt-get install ffmpeg libchromaprint-tools`

## Tests

```bash
cd backend
pytest                       # pure-logic tests run anywhere;
                             # integration tests skip if no Postgres
pytest tests/test_matching_unit.py -q
```

The matching, fingerprinting, and text-normalization logic is covered by
dependency-light unit tests; the full ingest→match→accrue→report flow is covered
by DB-backed integration tests (`tests/test_api_flow.py`).

---

## API overview

Versioned under `/api/v1`. Full interactive spec at `/docs`, schema at
`/api/v1/openapi.json`.

| Area | Endpoints |
|------|-----------|
| **Auth** | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/users` (admin) |
| **Catalog** | `POST/GET /catalog/artists`, `/catalog/rights-holders`, `POST/GET /catalog/tracks` |
| **Stations** | `POST/GET /stations` |
| **Ingest** | `POST /ingest/radio` (fingerprint), `POST /ingest/stream` (play-counts) |
| **Plays** | `GET /plays` (filter by station/track/status) |
| **Review queue** | `GET /reviews`, `GET /reviews/{id}/candidates`, `POST /reviews/{id}/resolve` |
| **Royalties** | `GET /royalties/holders`, `GET /royalties/statement.csv` |
| **Dashboard** | `GET /dashboard/summary`, `/top-tracks`, `/trends` |

### Roles

- **admin** — full control: catalog, stations, users, everything below.
- **reviewer** — ingest plays and resolve the match/review queue.
- **artist** — read-only dashboard + statements, auto-scoped to their own data.

---

## Matching engine

Each detected play is scored against the catalog on two signals:

1. **Fingerprint distance** (radio) — Chromaprint vectors compared by normalized
   Hamming distance with small offset alignment (tolerates snippets starting
   mid-track). Authoritative when present.
2. **Metadata fuzzy match** (streaming / RDS text) — rapidfuzz token-set ratio
   on normalized title + artist, feature-suffix aware.

Blended into a confidence in `[0,1]`, then:

- `≥ AUTO_CONFIRM_CONFIDENCE` (0.90) & unambiguous → **auto-matched**, royalties accrue.
- `≥ REVIEW_CONFIDENCE_FLOOR` (0.55) → **needs review** (best guess + queue item).
- below floor → **unmatched** (queued — nothing is silently dropped).
- Two candidates within 0.05 → **forced review** even at high confidence.

Thresholds are all env-configurable (see `.env.example`).

## Royalty calculation

`gross = rate_per_play × play_count`, split across each track's contributors by
`split_percent`, one ledger entry per rights-holder. Rate resolution:
station override → source-type default → config default. **Disputed** splits are
written with status `held` and excluded from payable totals. Re-running for a
play is idempotent.

---

## Deployment

### Live deployment

| Layer | URL / host | Notes |
|-------|-----------|-------|
| **Frontend** (Next.js) | https://music-royalty-tracker.vercel.app | Vercel, free (Hobby) |
| **Backend API** (FastAPI) | https://royalty-api-jj1s.onrender.com | Render free web service — `/docs`, `/health` |
| **Database** (Postgres) | `ep-sparkling-dust-adlvs10d-pooler.c-2.us-east-1.aws.neon.tech` | Neon free tier (pooled endpoint) |

Demo logins (seeded on first boot): `admin@royalty.local` / `admin-pass-123`,
`reviewer@royalty.local` / `reviewer-pass-123`, `ama@royalty.local` /
`artist-pass-123`.

> **Free-tier notes.** The Render free web service **spins down when idle** — the
> first request after a lull takes ~30–60 s to cold-start. Celery worker/beat and
> Redis are **not** on the free tier, so the scheduled radio-recorder /
> stream-poller automation is disabled in this deployment; the full request
> pipeline (ingest → match → accrue → review → report) still runs synchronously
> through the API. See the commented block in `render.yaml` to enable workers on a
> paid plan.

### How to redeploy

Both services are wired to this GitHub repo, so **a push to `main` auto-redeploys
both**:

- **Frontend (Vercel):** `git push` → Vercel rebuilds `frontend/` automatically.
  Manual: Vercel dashboard → **Deployments → ⋯ → Redeploy**. Project settings that
  must stay set: **Root Directory = `frontend`**, and env var
  **`NEXT_PUBLIC_API_URL`** = the backend URL (inlined at build time — change it,
  then redeploy).
- **Backend (Render):** `git push` → Render rebuilds the Docker image, runs
  `alembic upgrade head`, and (re)seeds if `SEED_ON_START=true`. Manual: Render
  dashboard → the service → **Manual Deploy**. Dashboard-managed env vars:
  `DATABASE_URL`, `ASYNC_DATABASE_URL` (both = your Neon string), `SECRET_KEY`
  (auto-generated), `CORS_ORIGINS` (the Vercel origin), `SEED_ON_START`.
- **Database (Neon):** managed — nothing to redeploy. Schema changes ship via the
  backend's Alembic migrations on its next deploy.

Anyone can reproduce this from scratch with `render.yaml` + `.env.example`: create
a Neon project, deploy the backend blueprint on Render with the Neon connection
string, then import `frontend/` on Vercel with `NEXT_PUBLIC_API_URL` pointed at the
Render URL. Full walkthrough below.

### Render (blueprint) — backend

`render.yaml` at the repo root defines a single **free** `royalty-api` web service
and expects an **external Neon Postgres** (free Render Postgres is time-limited).
Push to GitHub, then **New → Blueprint** and point Render at the repo. It prompts
for the `sync:false` env vars: paste your Neon string into both `DATABASE_URL` and
`ASYNC_DATABASE_URL` (the app coerces the driver and strips asyncpg-incompatible
SSL params automatically), and set `CORS_ORIGINS` to your Vercel origin.
`SECRET_KEY` is generated; `SEED_ON_START=true` is preset.

### Fly.io

```bash
cd backend
fly launch --no-deploy          # uses backend/fly.toml
fly secrets set SECRET_KEY=... DATABASE_URL=... ASYNC_DATABASE_URL=... REDIS_URL=...
fly deploy
```

Run the worker as a separate Fly process/app with command
`celery -A app.workers.celery_app worker`.

### Frontend (Vercel)

Import the repo at **vercel.com/new** and set **Root Directory = `frontend`** (the
backend folder is ignored — it lives on Render). Add env var **`NEXT_PUBLIC_API_URL`**
= the deployed API URL (legacy alias `NEXT_PUBLIC_API_BASE_URL` is also honored).
Next.js 15 App Router — otherwise zero-config on Vercel.

### Supabase

Point `DATABASE_URL` / `ASYNC_DATABASE_URL` at your Supabase Postgres connection
string (use the `psycopg2` and `asyncpg` drivers respectively). For audio
snippet storage, set `STORAGE_PROVIDER=supabase` with `SUPABASE_URL` and
`SUPABASE_SERVICE_KEY`.

---

## Legal & licensing notes

> This platform tracks and **estimates** royalties; it does not itself collect or
> distribute money. Read this before any production/commercial use in Ghana.

- **GHAMRO.** The Ghana Music Rights Organisation is the statutory collective
  management organisation for musical works. Exported statements are intended to
  **support** claims to GHAMRO (or direct licensee negotiation), not to replace
  the licensing frameworks under Ghana's **Copyright Act, 2005 (Act 690)** and
  Copyright Regulations, 2010 (L.I. 1962).
- **Rate cards are indicative.** The default GHS-per-play figures in
  `.env.example` are placeholders. Actual tariffs must come from GHAMRO's
  approved tariff schedule or a negotiated licence. Do not present estimates as
  amounts legally due.
- **Recording station streams** for fingerprinting must comply with the station's
  terms and applicable law. Store only the **short snippets / fingerprints**
  needed for identification, and treat reference catalog audio as licensed
  material — do not redistribute it. Fingerprints are derived data, not the
  recordings themselves.
- **Streaming platform data** (Spotify/Audiomack/Boomplay) requires a partner or
  rights-holder agreement — there is no public play-count API. The connectors in
  `app/workers/streaming.py` are integration points, not authorised feeds; wire
  them only under a valid agreement.
- **Splits & disputes.** Split percentages are asserted data entered by
  rights-holders/admins. Contested splits should be marked `disputed` (status
  `held`) and resolved through the review queue and, where necessary, GHAMRO's
  dispute process — the tool records evidence, it does not adjudicate ownership.
- **Personal data.** Payout references and user accounts are personal data under
  Ghana's **Data Protection Act, 2012 (Act 843)** — secure them accordingly.

Software is provided under the MIT License (see `LICENSE`). **No warranty**; the
authors are not liable for royalty amounts, matching decisions, or downstream
disputes.

---

## Repo layout

```
backend/
  app/
    api/routes/     auth, catalog, stations, ingest, plays, reviews, royalties, dashboard
    core/           security (JWT/bcrypt) + deps (auth, role guards)
    models/         SQLAlchemy: users, catalog, airplay, review, royalty
    schemas/        Pydantic request/response models
    services/       fingerprint, matching, royalty, reports, storage, text
    workers/        celery app, recorder, streaming connectors, tasks
    seed.py         idempotent demo data (runs the real pipeline)
  migrations/       Alembic
  tests/            unit + integration
frontend/           Next.js App Router dashboard + review queue
docker-compose.yml  full local stack
render.yaml         Render blueprint
```
