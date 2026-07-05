"""Royalty-calculation service: turn a matched play into ledger entries.

For a matched play we:
1. Resolve the applicable per-play rate (station override → source-type default
   → config default).
2. Compute ``gross = rate * play_count``.
3. Split the gross across the track's contributors by ``split_percent``.
4. Emit one ``RoyaltyLedgerEntry`` per rights-holder. Disputed splits are
   written with status ``held`` so they surface but don't count as payable.

Re-running for the same play is idempotent: existing entries are deleted first.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.airplay import Play, Station
from app.models.base import PlayMatchStatus, SourceType
from app.models.catalog import TrackContributor
from app.models.royalty import RoyaltyLedgerEntry, RoyaltyRate

PAYABLE_STATUSES = {PlayMatchStatus.auto_matched, PlayMatchStatus.confirmed}


async def resolve_rate(db: AsyncSession, station: Station) -> tuple[float, str]:
    """Return (amount_per_play, currency) for a station."""
    # Station-specific override
    stmt = select(RoyaltyRate).where(RoyaltyRate.station_id == station.id)
    rate = (await db.execute(stmt)).scalar_one_or_none()
    if rate:
        return rate.amount_per_play, rate.currency
    # Source-type default (station_id NULL)
    stmt = select(RoyaltyRate).where(
        RoyaltyRate.station_id.is_(None),
        RoyaltyRate.source_type == station.source_type,
    )
    rate = (await db.execute(stmt)).scalar_one_or_none()
    if rate:
        return rate.amount_per_play, rate.currency
    # Config fallback
    fallback = (
        settings.default_radio_rate_ghs
        if station.source_type == SourceType.radio
        else settings.default_stream_rate_ghs
    )
    return fallback, settings.currency


async def accrue_for_play(db: AsyncSession, play: Play) -> list[RoyaltyLedgerEntry]:
    """(Re)generate ledger entries for a single matched play. Idempotent."""
    await db.execute(delete(RoyaltyLedgerEntry).where(RoyaltyLedgerEntry.play_id == play.id))

    if play.match_status not in PAYABLE_STATUSES or play.track_id is None:
        return []

    station = (
        await db.execute(select(Station).where(Station.id == play.station_id))
    ).scalar_one()
    rate, currency = await resolve_rate(db, station)
    gross = rate * (play.play_count or 1)

    contributors = (
        (
            await db.execute(
                select(TrackContributor).where(TrackContributor.track_id == play.track_id)
            )
        )
        .scalars()
        .all()
    )
    entries: list[RoyaltyLedgerEntry] = []
    for c in contributors:
        amount = round(gross * (c.split_percent / 100.0), 6)
        entry = RoyaltyLedgerEntry(
            play_id=play.id,
            track_id=play.track_id,
            rights_holder_id=c.rights_holder_id,
            artist_id=c.artist_id,
            split_percent=c.split_percent,
            gross_amount=round(gross, 6),
            amount=amount,
            currency=currency,
            status="held" if c.disputed else "accrued",
        )
        db.add(entry)
        entries.append(entry)
    return entries
