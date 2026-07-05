# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Ghana music **airplay & royalty tracking platform**. It ingests plays from radio (audio fingerprinting of recorded station streams) and streaming platforms (Spotify/Audiomack/Boomplay play-counts), matches each play to a catalog track → artist → rights-holders with confidence scoring, routes ambiguous matches to a manual-review queue, and accrues royalties owed with GHAMRO-ready CSV export.

Monorepo: `backend/` (FastAPI + Celery) and `frontend/` (Next.js). Postgres, Redis, and object storage (local/S3/Supabase) back it.

## Commands

All backend commands run from `backend/`:

```bash
# Local dev without Docker
pip install -r requirements.txt
uvicorn app.main:app --reload            # API at :8000, docs at /docs

# Database migrations (Alembic, uses sync DATABASE_URL)
alembic upgrade head
alembic revision --autogenerate -m "message"

# Seed demo data (idempotent) — creates admin/reviewer/artist users, catalog, plays
python -m app.seed

# Tests (pytest, async mode auto)
pytest                                   # all
pytest tests/test_matching.py            # one file
pytest tests/test_matching.py::test_fingerprint_auto_match  # one test
pytest -k royalty                        # by keyword

# Workers (require Redis)
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

Full stack: `docker compose up --build` from the repo root (API, worker, beat, Postgres, Redis, frontend). Frontend dev: `cd frontend && npm install && npm run dev`.

## Architecture — the play lifecycle

The whole system is a pipeline that turns a detected play into money owed. Understanding this flow explains most of the code:

1. **Ingest** (`app/api/routes/ingest.py`) — `POST /ingest/radio` (fingerprint hash) or `/ingest/stream` (play-count + external ID). Every play, from any source, enters here. Workers do **not** write the DB directly — they call these endpoints (`app/workers/api_client.py`) so there is one pipeline and one source of truth.
2. **Match** (`app/services/matching.py`) — scores candidate tracks by fingerprint Hamming distance (radio) and/or rapidfuzz metadata similarity (streaming/RDS text), blends into a confidence in [0,1], and sets `Play.match_status`:
   - `>= auto_confirm_confidence` and unambiguous → `auto_matched`
   - `>= review_confidence_floor` → `needs_review` (+ a `ReviewItem`)
   - below floor → `unmatched` (+ a `ReviewItem`; nothing is silently dropped)
   - Two candidates within 0.05 → forced review even at high confidence (paying the wrong holder is the core risk).
3. **Accrue** (`app/services/royalty.py`) — for `auto_matched`/`confirmed` plays, resolves the rate (station override → source-type default → config), computes `gross = rate * play_count`, splits it across `TrackContributor` rows, and writes one `RoyaltyLedgerEntry` per rights-holder. Disputed splits get status `held`, not `accrued`. **Re-running is idempotent** (deletes existing entries for the play first).
4. **Review** (`app/api/routes/reviews.py`) — reviewers resolve queue items; resolving assigns the track, marks the play `confirmed`, and re-accrues.
5. **Report** (`app/services/reports.py`, `dashboard.py`) — aggregates the ledger into per-artist dashboards and CSV statements.

### Key invariants when editing

- **Sync vs async DB**: FastAPI handlers use the **async** engine/session (`get_db`, `AsyncSessionLocal`). Alembic, Celery workers, and the seed script use the **sync** engine (`SyncSessionLocal`). Both point at the same Postgres. Don't mix them.
- **Splits sum to 100**: enforced at the service/API layer (`catalog.create_track`), not the DB, so disputed/in-progress splits can exist. Royalty amounts are `gross * split_percent/100`.
- **Only `accrued` ledger entries count as payable.** `held` (disputed) and `paid` do not appear in "owed" totals.
- **Role scoping**: `artist` users are auto-scoped to their own `artist_id` in dashboard/royalty endpoints; admin/reviewer see all. Guards live in `app/core/deps.py` (`require_admin`, `require_reviewer`, `require_any`).
- **Fingerprinting degrades gracefully**: `app/services/fingerprint.py` returns `None`/empty when `fpcalc`/ffmpeg is absent (e.g. CI), and matching falls back to metadata — tests must not require the binaries.

### Enums are the state machine

`app/models/base.py` holds every status/role enum (`PlayMatchStatus`, `ReviewStatus`, `ContributorRole`, `SourceType`, `UserRole`). Changing match/accrual behavior usually means touching one of these plus the service that transitions it.

## Config

All settings are in `app/config.py` (`pydantic-settings`), with local-dev defaults so the stack boots before real credentials exist. Matching thresholds (`auto_confirm_confidence`, `review_confidence_floor`, `artist_fuzzy_threshold`, `fingerprint_match_threshold`) and royalty rates (`default_radio_rate_ghs`, `default_stream_rate_ghs`) are tuned here, not hard-coded in services.
