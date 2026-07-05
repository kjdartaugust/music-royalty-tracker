#!/usr/bin/env bash
# API entrypoint: wait for Postgres, run migrations, optionally seed, then serve.
set -euo pipefail

echo "Waiting for Postgres..."
python - <<'PY'
import time, os
from sqlalchemy import create_engine, text
url = os.getenv("DATABASE_URL", "postgresql+psycopg2://royalty:royalty@db:5432/royalty")
for i in range(60):
    try:
        create_engine(url).connect().execute(text("SELECT 1"))
        print("Postgres is up.")
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("Postgres did not become ready in time")
PY

echo "Running migrations..."
alembic upgrade head

if [ "${SEED_ON_START:-false}" = "true" ]; then
  echo "Seeding demo data..."
  python -m app.seed || echo "Seed skipped/failed (non-fatal)."
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
