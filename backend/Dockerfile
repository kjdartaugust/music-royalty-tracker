# Backend image: FastAPI API + Celery workers share this image.
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# System deps: ffmpeg (stream capture) + libchromaprint-tools (fpcalc fingerprints)
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        libchromaprint-tools \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Non-root runtime user
RUN useradd -m appuser && mkdir -p /data/audio && chown -R appuser /app /data
USER appuser

EXPOSE 8000

# Default: run the API. docker-compose overrides command for workers/beat.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
