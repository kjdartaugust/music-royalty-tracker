"""Royalty totals, per-holder aggregates, and CSV statement export."""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db, require_any
from app.models.base import UserRole
from app.models.user import User
from app.services.reports import rights_holder_totals, royalty_statement_csv

router = APIRouter()


def _scope_artist(user: User, artist_id: uuid.UUID | None) -> uuid.UUID | None:
    """Artists may only see their own data; admins/reviewers see all."""
    if user.role == UserRole.artist:
        return user.artist_id
    return artist_id


@router.get("/holders")
async def holder_totals(
    artist_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any),
) -> list[dict]:
    return await rights_holder_totals(db, _scope_artist(user, artist_id))


@router.get("/statement.csv")
async def statement_csv(
    artist_id: uuid.UUID | None = None,
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    csv_data = await royalty_statement_csv(
        db, artist_id=_scope_artist(user, artist_id), start=start, end=end
    )
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=royalty_statement.csv"},
    )
