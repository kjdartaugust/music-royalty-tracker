"""Play listing + filtering."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_any
from app.models.airplay import Play
from app.models.base import PlayMatchStatus
from app.models.user import User
from app.schemas.airplay import PlayRead

router = APIRouter()


@router.get("", response_model=list[PlayRead])
async def list_plays(
    station_id: uuid.UUID | None = None,
    track_id: uuid.UUID | None = None,
    match_status: PlayMatchStatus | None = None,
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_any),
) -> list[Play]:
    stmt = select(Play).order_by(Play.played_at.desc()).limit(limit).offset(offset)
    if station_id:
        stmt = stmt.where(Play.station_id == station_id)
    if track_id:
        stmt = stmt.where(Play.track_id == track_id)
    if match_status:
        stmt = stmt.where(Play.match_status == match_status)
    return list((await db.execute(stmt)).scalars().all())
