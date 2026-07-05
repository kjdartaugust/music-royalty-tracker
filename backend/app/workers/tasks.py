"""Celery tasks: record radio stations and poll streaming platforms.

Tasks push detections into the API ingest endpoints (see api_client) so all
plays traverse the same match → accrue pipeline.
"""
from __future__ import annotations

from datetime import UTC, datetime

from app.workers import api_client
from app.workers.celery_app import celery_app
from app.workers.recorder import capture_and_fingerprint
from app.workers.streaming import CONNECTORS


@celery_app.task(name="app.workers.tasks.record_station", bind=True, max_retries=2)
def record_station(self, station_id: str, stream_url: str) -> dict:
    """Record + fingerprint one station, then ingest the detection."""
    captured = capture_and_fingerprint(stream_url)
    if not captured:
        return {"station_id": station_id, "status": "no_capture"}
    fp_hash, snippet_uri = captured
    payload = {
        "station_id": station_id,
        "played_at": datetime.now(UTC).isoformat(),
        "fp_hash": fp_hash,
        "audio_snippet_uri": snippet_uri,
    }
    try:
        return api_client.post_ingest("/ingest/radio", payload)
    except Exception as exc:  # network/api hiccup → retry
        raise self.retry(exc=exc, countdown=30) from exc


@celery_app.task(name="app.workers.tasks.record_all_stations")
def record_all_stations() -> dict:
    """Fan out a recording task per active radio station."""
    stations = api_client.list_stations("radio")
    dispatched = 0
    for s in stations:
        if s.get("stream_url"):
            record_station.delay(s["id"], s["stream_url"])
            dispatched += 1
    return {"dispatched": dispatched}


@celery_app.task(name="app.workers.tasks.poll_all_streams")
def poll_all_streams() -> dict:
    """Poll each enabled streaming connector and ingest play-count rows.

    Rows are attributed to the platform's station record (matched by
    ``platform`` name). Stations for streaming platforms must be pre-created.
    """
    stations = api_client.list_stations("stream")
    by_platform = {s.get("platform"): s for s in stations if s.get("platform")}
    ingested = 0
    for platform, connector in CONNECTORS.items():
        station = by_platform.get(platform)
        if not station or not connector.enabled():
            continue
        for row in connector.fetch():
            payload = {
                "station_id": station["id"],
                "played_at": row.played_at.isoformat(),
                "play_count": row.play_count,
                "platform": platform,
                "external_track_id": row.external_track_id,
                "detected_title": row.detected_title,
                "detected_artist": row.detected_artist,
            }
            try:
                api_client.post_ingest("/ingest/stream", payload)
                ingested += 1
            except Exception:
                continue
    return {"ingested": ingested}
