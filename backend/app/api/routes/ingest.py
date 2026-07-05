"""Ingest endpoints for recorder workers and streaming pollers.

These are the funnel every detected play flows through:
``ingest → create Play → match_play → (auto) accrue royalties``.
Called by background workers (with a service token) but also usable directly
for manual/backfill ingestion by admins.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_reviewer
from app.models.airplay import Play, Station
from app.models.base import PlayMatchStatus, SourceType
from app.models.user import User
from app.schemas.airplay import IngestResult, RadioIngest, StreamPlayIngest
from app.services import fingerprint as fp
from app.services.matching import match_play
from app.services.royalty import accrue_for_play

router = APIRouter()


async def _finalize(db: AsyncSession, play: Play) -> IngestResult:
    if play.match_status == PlayMatchStatus.auto_matched:
        await accrue_for_play(db, play)
    await db.commit()
    await db.refresh(play)
    return IngestResult(
        play_id=play.id,
        match_status=play.match_status,
        match_confidence=play.match_confidence,
        matched_track_id=play.track_id,
    )


@router.post("/radio", response_model=IngestResult, status_code=201)
async def ingest_radio(
    payload: RadioIngest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_reviewer),
) -> IngestResult:
    station = (
        await db.execute(select(Station).where(Station.id == payload.station_id))
    ).scalar_one_or_none()
    if not station:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Station not found")

    play = Play(
        station_id=station.id,
        source_type=SourceType.radio,
        played_at=payload.played_at,
        play_count=1,
        detected_title=payload.detected_title,
        detected_artist=payload.detected_artist,
        audio_snippet_uri=payload.audio_snippet_uri,
        match_status=PlayMatchStatus.unmatched,
    )
    db.add(play)
    await db.flush()  # assign play.id for candidate/review rows

    fp_vector = fp.decode_fp_hash(payload.fp_hash) if payload.fp_hash else None
    await match_play(db, play, fp_vector=fp_vector)
    return await _finalize(db, play)


@router.post("/stream", response_model=IngestResult, status_code=201)
async def ingest_stream(
    payload: StreamPlayIngest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_reviewer),
) -> IngestResult:
    station = (
        await db.execute(select(Station).where(Station.id == payload.station_id))
    ).scalar_one_or_none()
    if not station:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Station not found")

    play = Play(
        station_id=station.id,
        source_type=SourceType.stream,
        played_at=payload.played_at,
        play_count=payload.play_count,
        detected_title=payload.detected_title,
        detected_artist=payload.detected_artist,
        match_status=PlayMatchStatus.unmatched,
    )
    db.add(play)
    await db.flush()

    # Streaming ingests: prefer direct external-id match, else metadata match.
    from app.models.catalog import Track

    matched = None
    if payload.external_track_id:
        col = {
            "spotify": Track.spotify_id,
            "audiomack": Track.audiomack_id,
            "boomplay": Track.boomplay_id,
        }.get(payload.platform.lower())
        if col is not None:
            matched = (
                await db.execute(select(Track).where(col == payload.external_track_id))
            ).scalar_one_or_none()

    if matched:
        play.track_id = matched.id
        play.match_status = PlayMatchStatus.auto_matched
        play.match_confidence = 1.0
    else:
        await match_play(db, play)

    return await _finalize(db, play)
