"""Per-artist / global dashboard aggregates: totals, top tracks, trends."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.deps import get_db, require_any
from app.models.airplay import Play
from app.models.base import PlayMatchStatus, ReviewStatus, UserRole
from app.models.catalog import Track
from app.models.review import ReviewItem
from app.models.royalty import RoyaltyLedgerEntry
from app.models.user import User
from app.schemas.review import DashboardSummary, RoyaltyByTrack, TrendPoint

router = APIRouter()

MATCHED = (PlayMatchStatus.auto_matched, PlayMatchStatus.confirmed)


def _artist_scope(user: User, artist_id: uuid.UUID | None) -> uuid.UUID | None:
    return user.artist_id if user.role == UserRole.artist else artist_id


@router.get("/summary", response_model=DashboardSummary)
async def summary(
    artist_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any),
) -> DashboardSummary:
    scope = _artist_scope(user, artist_id)

    ledger_filter = []
    if scope:
        ledger_filter.append(RoyaltyLedgerEntry.artist_id == scope)

    total_plays = (await db.execute(select(func.count(Play.id)))).scalar_one()
    matched = (
        await db.execute(
            select(func.count(Play.id)).where(Play.match_status.in_(MATCHED))
        )
    ).scalar_one()
    unmatched = (
        await db.execute(
            select(func.count(Play.id)).where(
                Play.match_status == PlayMatchStatus.unmatched
            )
        )
    ).scalar_one()
    queue = (
        await db.execute(
            select(func.count(ReviewItem.id)).where(ReviewItem.status == ReviewStatus.open)
        )
    ).scalar_one()
    stations = (await db.execute(select(func.count(func.distinct(Play.station_id))))).scalar_one()

    royalty_stmt = select(func.coalesce(func.sum(RoyaltyLedgerEntry.amount), 0.0)).where(
        RoyaltyLedgerEntry.status == "accrued"
    )
    for f in ledger_filter:
        royalty_stmt = royalty_stmt.where(f)
    est = (await db.execute(royalty_stmt)).scalar_one()

    return DashboardSummary(
        total_plays=total_plays,
        matched_plays=matched,
        unmatched_plays=unmatched,
        review_queue_size=queue,
        distinct_stations=stations,
        estimated_royalties=round(float(est), 2),
        currency=settings.currency,
    )


@router.get("/top-tracks", response_model=list[RoyaltyByTrack])
async def top_tracks(
    artist_id: uuid.UUID | None = None,
    limit: int = Query(default=10, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any),
) -> list[RoyaltyByTrack]:
    scope = _artist_scope(user, artist_id)
    stmt = (
        select(
            Track.id,
            Track.title,
            func.coalesce(func.sum(Play.play_count), 0).label("plays"),
            func.coalesce(func.sum(RoyaltyLedgerEntry.amount), 0.0).label("royalties"),
        )
        .join(RoyaltyLedgerEntry, RoyaltyLedgerEntry.track_id == Track.id)
        .join(Play, RoyaltyLedgerEntry.play_id == Play.id)
        .where(RoyaltyLedgerEntry.status == "accrued")
        .group_by(Track.id, Track.title)
        .order_by(func.sum(RoyaltyLedgerEntry.amount).desc())
        .limit(limit)
    )
    if scope:
        stmt = stmt.where(RoyaltyLedgerEntry.artist_id == scope)
    rows = (await db.execute(stmt)).all()
    return [
        RoyaltyByTrack(
            track_id=r.id, title=r.title, plays=int(r.plays), estimated_royalties=round(float(r.royalties), 2)
        )
        for r in rows
    ]


@router.get("/trends", response_model=list[TrendPoint])
async def trends(
    artist_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any),
) -> list[TrendPoint]:
    scope = _artist_scope(user, artist_id)
    day = func.date_trunc("day", Play.played_at)
    stmt = (
        select(
            day.label("day"),
            func.coalesce(func.sum(Play.play_count), 0).label("plays"),
            func.coalesce(func.sum(RoyaltyLedgerEntry.amount), 0.0).label("royalties"),
        )
        .join(RoyaltyLedgerEntry, RoyaltyLedgerEntry.play_id == Play.id)
        .where(RoyaltyLedgerEntry.status == "accrued")
        .group_by(day)
        .order_by(day)
    )
    if scope:
        stmt = stmt.where(RoyaltyLedgerEntry.artist_id == scope)
    rows = (await db.execute(stmt)).all()
    return [
        TrendPoint(
            date=r.day.date().isoformat(), plays=int(r.plays), royalties=round(float(r.royalties), 2)
        )
        for r in rows
    ]
