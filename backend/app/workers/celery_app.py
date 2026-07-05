"""Celery application + beat schedule for recorders and streaming pollers.

Workers do not touch the DB directly; they push detections through the API's
ingest endpoints so every play flows through the same match → accrue pipeline.
This keeps a single source of truth and lets the API scale independently.
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.config import settings

celery_app = Celery(
    "royalty",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Africa/Accra",
    enable_utc=True,
    task_track_started=True,
)

# Periodic work: sample every active radio station, poll streaming daily.
celery_app.conf.beat_schedule = {
    "record-radio-stations": {
        "task": "app.workers.tasks.record_all_stations",
        "schedule": crontab(minute="*/5"),  # every 5 minutes
    },
    "poll-streaming-platforms": {
        "task": "app.workers.tasks.poll_all_streams",
        "schedule": crontab(minute=0, hour=3),  # daily 03:00 Accra
    },
}
