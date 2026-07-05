"""Manual-review queue: match candidates and reviewer decisions."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import ReviewStatus, TimestampMixin, uuid_pk


class MatchCandidate(Base, TimestampMixin):
    """A scored candidate track for a play, produced by the matching engine."""

    __tablename__ = "match_candidates"

    id: Mapped[uuid.UUID] = uuid_pk()
    play_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plays.id", ondelete="CASCADE"), nullable=False
    )
    track_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    fingerprint_distance: Mapped[float | None] = mapped_column(Float)
    title_similarity: Mapped[float | None] = mapped_column(Float)
    artist_similarity: Mapped[float | None] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(32), default="fingerprint")  # fingerprint|metadata|external

    play = relationship("Play", back_populates="candidates")
    track = relationship("Track")


class ReviewItem(Base, TimestampMixin):
    """A queued item requiring human resolution (ambiguous match or split dispute)."""

    __tablename__ = "review_items"

    id: Mapped[uuid.UUID] = uuid_pk()
    play_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plays.id", ondelete="CASCADE")
    )
    track_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="SET NULL")
    )
    reason: Mapped[str] = mapped_column(String(64), nullable=False)  # ambiguous_match|split_dispute|low_confidence
    detail: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, name="review_status"),
        default=ReviewStatus.open,
        nullable=False,
        index=True,
    )
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    resolved_track_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="SET NULL")
    )
    resolution_note: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    play = relationship("Play")
