"""Catalog CRUD: artists, rights-holders, and tracks with splits."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import get_db, require_admin
from app.models.catalog import Artist, RightsHolder, Track, TrackContributor
from app.models.user import User
from app.schemas.catalog import (
    ArtistCreate,
    ArtistRead,
    RightsHolderCreate,
    RightsHolderRead,
    TrackCreate,
    TrackRead,
)
from app.services.text import normalize

router = APIRouter()


# ---------- Artists ----------
@router.post("/artists", response_model=ArtistRead, status_code=201)
async def create_artist(
    payload: ArtistCreate, db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)
) -> Artist:
    artist = Artist(
        name=payload.name,
        normalized_name=normalize(payload.name),
        aliases=payload.aliases,
        country=payload.country,
        ghamro_member_id=payload.ghamro_member_id,
    )
    db.add(artist)
    await db.commit()
    await db.refresh(artist)
    return artist


@router.get("/artists", response_model=list[ArtistRead])
async def list_artists(
    q: str | None = Query(default=None), db: AsyncSession = Depends(get_db)
) -> list[Artist]:
    stmt = select(Artist).order_by(Artist.name)
    if q:
        stmt = stmt.where(Artist.normalized_name.contains(normalize(q)))
    return list((await db.execute(stmt)).scalars().all())


# ---------- Rights holders ----------
@router.post("/rights-holders", response_model=RightsHolderRead, status_code=201)
async def create_rights_holder(
    payload: RightsHolderCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> RightsHolder:
    rh = RightsHolder(**payload.model_dump())
    db.add(rh)
    await db.commit()
    await db.refresh(rh)
    return rh


@router.get("/rights-holders", response_model=list[RightsHolderRead])
async def list_rights_holders(db: AsyncSession = Depends(get_db)) -> list[RightsHolder]:
    return list((await db.execute(select(RightsHolder))).scalars().all())


# ---------- Tracks ----------
@router.post("/tracks", response_model=TrackRead, status_code=201)
async def create_track(
    payload: TrackCreate, db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)
) -> Track:
    total = sum(c.split_percent for c in payload.contributors)
    if payload.contributors and abs(total - 100.0) > 0.01:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Contributor splits must sum to 100 (got {total}).",
        )
    track = Track(
        title=payload.title,
        normalized_title=normalize(payload.title),
        primary_artist_name=payload.primary_artist_name,
        isrc=payload.isrc,
        duration_seconds=payload.duration_seconds,
        release_year=payload.release_year,
        spotify_id=payload.spotify_id,
        audiomack_id=payload.audiomack_id,
        boomplay_id=payload.boomplay_id,
    )
    for c in payload.contributors:
        track.contributors.append(
            TrackContributor(
                rights_holder_id=c.rights_holder_id,
                artist_id=c.artist_id,
                role=c.role,
                split_percent=c.split_percent,
                disputed=c.disputed,
            )
        )
    db.add(track)
    await db.commit()
    # reload with contributors
    stmt = select(Track).options(selectinload(Track.contributors)).where(Track.id == track.id)
    return (await db.execute(stmt)).scalar_one()


@router.get("/tracks", response_model=list[TrackRead])
async def list_tracks(
    q: str | None = Query(default=None), db: AsyncSession = Depends(get_db)
) -> list[Track]:
    stmt = select(Track).options(selectinload(Track.contributors)).order_by(Track.title)
    if q:
        stmt = stmt.where(Track.normalized_title.contains(normalize(q)))
    return list((await db.execute(stmt)).scalars().all())


@router.get("/tracks/{track_id}", response_model=TrackRead)
async def get_track(track_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> Track:
    stmt = select(Track).options(selectinload(Track.contributors)).where(Track.id == track_id)
    track = (await db.execute(stmt)).scalar_one_or_none()
    if not track:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Track not found")
    return track
