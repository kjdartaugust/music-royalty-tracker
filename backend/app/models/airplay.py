"""Airplay domain: stations, detected plays, and fingerprint references."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import (
    PlayMatchStatus,
    SourceType,
    TimestampMixin,
    uuid_pk,
)


class Station(Base, TimestampMixin):
    """A radio station stream or a streaming platform 'source'."""

    __tablename__ = "stations"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type"), default=SourceType.radio, nullable=False
    )
    stream_url: Mapped[str | None] = mapped_column(Text)  # for radio recorders
    platform: Mapped[str | None] = mapped_column(String(64))  # spotify|audiomack|boomplay
    city: Mapped[str | None] = mapped_column(String(128))
    region: Mapped[str | None] = mapped_column(String(128))
    country: Mapped[str] = mapped_column(String(2), default="GH")
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    plays = relationship("Play", back_populates="station")


class Fingerprint(Base, TimestampMixin):
    """Chromaprint fingerprint for a catalog track (one per reference snippet)."""

    __tablename__ = "fingerprints"

    id: Mapped[uuid.UUID] = uuid_pk()
    track_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False
    )
    # Chromaprint compressed fingerprint (base64 string from fpcalc)
    fp_hash: Mapped[str] = mapped_column(Text, nullable=False)
    # Decoded 32-bit int vector packed for fast Hamming comparison
    fp_vector: Mapped[bytes | None] = mapped_column(LargeBinary)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    acoustid: Mapped[str | None] = mapped_column(String(64), index=True)

    track = relationship("Track", back_populates="fingerprints")


class Play(Base, TimestampMixin):
    """A single detected play event on a station/platform at a point in time."""

    __tablename__ = "plays"

    id: Mapped[uuid.UUID] = uuid_pk()
    station_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stations.id", ondelete="CASCADE"), nullable=False
    )
    track_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="SET NULL")
    )
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type"), nullable=False
    )
    played_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    # For streaming ingests: number of plays this row represents (radio = 1).
    play_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    match_status: Mapped[PlayMatchStatus] = mapped_column(
        Enum(PlayMatchStatus, name="play_match_status"),
        default=PlayMatchStatus.unmatched,
        nullable=False,
        index=True,
    )
    match_confidence: Mapped[float | None] = mapped_column(Float)
    # Raw detected metadata (station RDS text, platform title/artist strings).
    detected_title: Mapped[str | None] = mapped_column(String(512))
    detected_artist: Mapped[str | None] = mapped_column(String(255))
    fingerprint_distance: Mapped[float | None] = mapped_column(Float)
    audio_snippet_uri: Mapped[str | None] = mapped_column(Text)

    station = relationship("Station", back_populates="plays")
    track = relationship("Track", back_populates="plays")
    candidates = relationship(
        "MatchCandidate", back_populates="play", cascade="all, delete-orphan"
    )
    ledger_entries = relationship("RoyaltyLedgerEntry", back_populates="play")
