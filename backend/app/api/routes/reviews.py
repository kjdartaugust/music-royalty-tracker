"""Manual-review queue: list ambiguous/low-confidence items and resolve them."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_reviewer
from app.models.airplay import Play
from app.models.base import PlayMatchStatus, ReviewStatus
from app.models.review import MatchCandidate, ReviewItem
from app.models.user import User
from app.schemas.review import MatchCandidateRead, ReviewItemRead, ReviewResolve
from app.services.royalty import accrue_for_play

router = APIRouter()


@router.get("", response_model=list[ReviewItemRead])
async def list_review_items(
    open_only: bool = True,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_reviewer),
) -> list[ReviewItem]:
    stmt = select(ReviewItem).order_by(ReviewItem.created_at.asc())
    if open_only:
        stmt = stmt.where(ReviewItem.status == ReviewStatus.open)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/{item_id}/candidates", response_model=list[MatchCandidateRead])
async def item_candidates(
    item_id: uuid.UUID, db: AsyncSession = Depends(get_db), _: User = Depends(require_reviewer)
) -> list[MatchCandidate]:
    item = (
        await db.execute(select(ReviewItem).where(ReviewItem.id == item_id))
    ).scalar_one_or_none()
    if not item or not item.play_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review item or play not found")
    stmt = (
        select(MatchCandidate)
        .where(MatchCandidate.play_id == item.play_id)
        .order_by(MatchCandidate.confidence.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


@router.post("/{item_id}/resolve", response_model=ReviewItemRead)
async def resolve_item(
    item_id: uuid.UUID,
    payload: ReviewResolve,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_reviewer),
) -> ReviewItem:
    item = (
        await db.execute(select(ReviewItem).where(ReviewItem.id == item_id))
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review item not found")
    if item.status != ReviewStatus.open:
        raise HTTPException(status.HTTP_409_CONFLICT, "Review item already closed")

    item.resolved_by = user.id
    item.resolved_at = datetime.now(UTC)
    item.resolution_note = payload.note

    if payload.dismiss:
        item.status = ReviewStatus.dismissed
    else:
        if not payload.resolved_track_id:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "resolved_track_id required unless dismissing",
            )
        item.status = ReviewStatus.resolved
        item.resolved_track_id = payload.resolved_track_id
        # Confirm the play and (re)accrue royalties with the reviewer's choice.
        if item.play_id:
            play = (
                await db.execute(select(Play).where(Play.id == item.play_id))
            ).scalar_one()
            play.track_id = payload.resolved_track_id
            play.match_status = PlayMatchStatus.confirmed
            play.match_confidence = 1.0
            await accrue_for_play(db, play)

    await db.commit()
    await db.refresh(item)
    return item
