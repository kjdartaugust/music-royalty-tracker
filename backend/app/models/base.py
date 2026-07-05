"""Shared column mixins and enums for models."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UserRole(str, enum.Enum):
    admin = "admin"
    reviewer = "reviewer"
    artist = "artist"


class SourceType(str, enum.Enum):
    radio = "radio"
    stream = "stream"


class ContributorRole(str, enum.Enum):
    primary = "primary"
    featured = "featured"
    producer = "producer"
    writer = "writer"
    publisher = "publisher"
    label = "label"


class PlayMatchStatus(str, enum.Enum):
    unmatched = "unmatched"
    auto_matched = "auto_matched"
    needs_review = "needs_review"
    confirmed = "confirmed"
    rejected = "rejected"


class ReviewStatus(str, enum.Enum):
    open = "open"
    resolved = "resolved"
    dismissed = "dismissed"
