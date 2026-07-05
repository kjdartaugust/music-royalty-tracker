"""Catalog domain: artists, rights-holders, tracks, and split contributions."""
from __future__ import annotations

import uuid

from sqlalchemy import Enum, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import ContributorRole, TimestampMixin, uuid_pk


class Artist(Base, TimestampMixin):
    __tablename__ = "artists"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    # normalized/lowercased name for fuzzy resolution
    normalized_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    aliases: Mapped[str | None] = mapped_column(Text)  # comma-separated known aliases
    country: Mapped[str] = mapped_column(String(2), default="GH")
    ghamro_member_id: Mapped[str | None] = mapped_column(String(64))

    users = relationship("User", back_populates="artist")
    contributions = relationship("TrackContributor", back_populates="artist")


class RightsHolder(Base, TimestampMixin):
    """A payable entity — could be an artist, label, publisher, or producer."""

    __tablename__ = "rights_holders"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), default="artist")  # artist|label|publisher
    payout_reference: Mapped[str | None] = mapped_column(String(255))  # bank/momo ref
    artist_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("artists.id", ondelete="SET NULL")
    )

    contributions = relationship("TrackContributor", back_populates="rights_holder")


class Track(Base, TimestampMixin):
    __tablename__ = "tracks"

    id: Mapped[uuid.UUID] = uuid_pk()
    title: Mapped[str] = mapped_column(String(512), index=True, nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(512), index=True, nullable=False)
    primary_artist_name: Mapped[str] = mapped_column(String(255), nullable=False)
    isrc: Mapped[str | None] = mapped_column(String(15), unique=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    release_year: Mapped[int | None] = mapped_column(Integer)
    # External IDs for streaming reconciliation
    spotify_id: Mapped[str | None] = mapped_column(String(64), index=True)
    audiomack_id: Mapped[str | None] = mapped_column(String(64), index=True)
    boomplay_id: Mapped[str | None] = mapped_column(String(64), index=True)

    contributors = relationship(
        "TrackContributor", back_populates="track", cascade="all, delete-orphan"
    )
    fingerprints = relationship(
        "Fingerprint", back_populates="track", cascade="all, delete-orphan"
    )
    plays = relationship("Play", back_populates="track")


class TrackContributor(Base, TimestampMixin):
    """A split row: who is owed what percentage of a track, in which role.

    ``split_percent`` values for a given track should sum to 100 (enforced at
    the service layer, not the DB, to allow disputed/in-progress states).
    """

    __tablename__ = "track_contributors"
    __table_args__ = (
        UniqueConstraint("track_id", "rights_holder_id", "role", name="uq_track_holder_role"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    track_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False
    )
    rights_holder_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("rights_holders.id", ondelete="CASCADE"), nullable=False
    )
    artist_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("artists.id", ondelete="SET NULL")
    )
    role: Mapped[ContributorRole] = mapped_column(
        Enum(ContributorRole, name="contributor_role"), nullable=False
    )
    split_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # True when the split is contested and should not auto-pay out.
    disputed: Mapped[bool] = mapped_column(default=False, nullable=False)

    track = relationship("Track", back_populates="contributors")
    rights_holder = relationship("RightsHolder", back_populates="contributions")
    artist = relationship("Artist", back_populates="contributions")
