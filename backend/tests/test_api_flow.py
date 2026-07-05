"""End-to-end flow: catalog → station → radio ingest → match → royalty ledger.

Exercises the full pipeline via HTTP against a real Postgres.
"""
import random

import pytest

from app.services import fingerprint as fp

pytestmark = pytest.mark.asyncio


def _vec(seed, n=120):
    r = random.Random(seed)
    return [r.getrandbits(32) for _ in range(n)]


async def _seed_catalog(client, headers):
    # rights holder
    rh = await client.post(
        "/api/v1/catalog/rights-holders",
        json={"name": "Sarkodie", "kind": "artist"},
        headers=headers,
    )
    assert rh.status_code == 201, rh.text
    rh_id = rh.json()["id"]

    # track with a single 100% split
    track = await client.post(
        "/api/v1/catalog/tracks",
        json={
            "title": "Country Side",
            "primary_artist_name": "Sarkodie",
            "contributors": [
                {"rights_holder_id": rh_id, "role": "primary", "split_percent": 100}
            ],
        },
        headers=headers,
    )
    assert track.status_code == 201, track.text
    return track.json()["id"], rh_id


async def _register_fingerprint(db, track_id):
    """Attach a reference fingerprint directly (fpcalc not needed in CI)."""
    from app.models.airplay import Fingerprint

    vec = _vec(777)
    db.add(
        Fingerprint(
            track_id=track_id, fp_hash="synthetic", fp_vector=fp.pack_vector(vec)
        )
    )
    await db.commit()
    return vec


async def test_split_validation_rejects_bad_sum(client, auth_headers):
    resp = await client.post(
        "/api/v1/catalog/tracks",
        json={
            "title": "Bad Splits",
            "primary_artist_name": "X",
            "contributors": [
                {"rights_holder_id": "00000000-0000-0000-0000-000000000000",
                 "role": "primary", "split_percent": 50}
            ],
        },
        headers=auth_headers,
    )
    assert resp.status_code == 422


async def test_full_radio_flow_accrues_royalties(client, db, auth_headers, monkeypatch):
    track_id, _ = await _seed_catalog(client, auth_headers)

    # Patch decode so the ingest fp_hash decodes to a known vector.
    ref_vec = await _register_fingerprint(db, track_id)
    monkeypatch.setattr(fp, "decode_fp_hash", lambda h: ref_vec)

    # station
    station = await client.post(
        "/api/v1/stations",
        json={"name": "YFM", "source_type": "radio", "stream_url": "http://x"},
        headers=auth_headers,
    )
    station_id = station.json()["id"]

    # ingest a radio detection
    ingest = await client.post(
        "/api/v1/ingest/radio",
        json={
            "station_id": station_id,
            "played_at": "2026-07-01T10:00:00Z",
            "fp_hash": "anything",
            "detected_title": "Country Side",
            "detected_artist": "Sarkodie",
        },
        headers=auth_headers,
    )
    assert ingest.status_code == 201, ingest.text
    body = ingest.json()
    assert body["match_status"] == "auto_matched"
    assert body["matched_track_id"] == track_id

    # dashboard reflects accrued royalties
    summary = await client.get("/api/v1/dashboard/summary", headers=auth_headers)
    data = summary.json()
    assert data["matched_plays"] == 1
    assert data["estimated_royalties"] > 0

    # CSV statement exports
    csv = await client.get("/api/v1/royalties/statement.csv", headers=auth_headers)
    assert csv.status_code == 200
    assert "rights_holder" in csv.text


async def test_low_confidence_goes_to_review(client, db, auth_headers, monkeypatch):
    await _seed_catalog(client, auth_headers)
    # No fingerprint registered + garbage metadata → should not auto-match.
    monkeypatch.setattr(fp, "decode_fp_hash", lambda h: [])

    station = await client.post(
        "/api/v1/stations",
        json={"name": "Hitz", "source_type": "radio"},
        headers=auth_headers,
    )
    station_id = station.json()["id"]

    ingest = await client.post(
        "/api/v1/ingest/radio",
        json={
            "station_id": station_id,
            "played_at": "2026-07-01T11:00:00Z",
            "fp_hash": "",
            "detected_title": "Completely Unknown Song ZZZ",
            "detected_artist": "Nobody",
        },
        headers=auth_headers,
    )
    assert ingest.status_code == 201
    assert ingest.json()["match_status"] in ("unmatched", "needs_review")

    reviews = await client.get("/api/v1/reviews", headers=auth_headers)
    assert reviews.status_code == 200
    assert len(reviews.json()) >= 1
