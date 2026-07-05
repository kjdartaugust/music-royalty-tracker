"""Exportable royalty reports for collecting societies (GHAMRO) / negotiation."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.airplay import Play, Station
from app.models.catalog import RightsHolder, Track
from app.models.royalty import RoyaltyLedgerEntry


async def royalty_statement_csv(
    db: AsyncSession,
    artist_id: uuid.UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> str:
    """Per-play royalty statement suitable for GHAMRO submission."""
    stmt = (
        select(
            Play.played_at,
            Station.name.label("station"),
            Station.source_type,
            Track.title,
            Track.isrc,
            RightsHolder.name.label("rights_holder"),
            RoyaltyLedgerEntry.split_percent,
            RoyaltyLedgerEntry.amount,
            RoyaltyLedgerEntry.currency,
            RoyaltyLedgerEntry.status,
        )
        .join(Play, RoyaltyLedgerEntry.play_id == Play.id)
        .join(Station, Play.station_id == Station.id)
        .join(Track, RoyaltyLedgerEntry.track_id == Track.id)
        .join(RightsHolder, RoyaltyLedgerEntry.rights_holder_id == RightsHolder.id)
        .order_by(Play.played_at.desc())
    )
    if artist_id:
        stmt = stmt.where(RoyaltyLedgerEntry.artist_id == artist_id)
    if start:
        stmt = stmt.where(Play.played_at >= start)
    if end:
        stmt = stmt.where(Play.played_at <= end)

    rows = (await db.execute(stmt)).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "played_at",
            "station",
            "source_type",
            "track_title",
            "isrc",
            "rights_holder",
            "split_percent",
            "amount",
            "currency",
            "status",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.played_at.isoformat(),
                r.station,
                r.source_type.value if hasattr(r.source_type, "value") else r.source_type,
                r.title,
                r.isrc or "",
                r.rights_holder,
                f"{r.split_percent:.2f}",
                f"{r.amount:.4f}",
                r.currency,
                r.status,
            ]
        )
    return buf.getvalue()


async def rights_holder_totals(
    db: AsyncSession, artist_id: uuid.UUID | None = None
) -> list[dict]:
    """Aggregate payable totals per rights-holder."""
    stmt = (
        select(
            RightsHolder.id,
            RightsHolder.name,
            func.coalesce(func.sum(RoyaltyLedgerEntry.amount), 0.0).label("total"),
            RoyaltyLedgerEntry.currency,
        )
        .join(RightsHolder, RoyaltyLedgerEntry.rights_holder_id == RightsHolder.id)
        .where(RoyaltyLedgerEntry.status == "accrued")
        .group_by(RightsHolder.id, RightsHolder.name, RoyaltyLedgerEntry.currency)
        .order_by(func.sum(RoyaltyLedgerEntry.amount).desc())
    )
    if artist_id:
        stmt = stmt.where(RoyaltyLedgerEntry.artist_id == artist_id)
    rows = (await db.execute(stmt)).all()
    return [
        {"rights_holder_id": str(r.id), "name": r.name, "total": float(r.total), "currency": r.currency}
        for r in rows
    ]
