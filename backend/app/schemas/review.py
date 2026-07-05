"""Review-queue and dashboard schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.base import ReviewStatus


class MatchCandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    track_id: uuid.UUID
    confidence: float
    fingerprint_distance: float | None
    title_similarity: float | None
    artist_similarity: float | None
    method: str


class ReviewItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    play_id: uuid.UUID | None
    track_id: uuid.UUID | None
    reason: str
    detail: str | None
    status: ReviewStatus
    resolved_at: datetime | None


class ReviewResolve(BaseModel):
    resolved_track_id: uuid.UUID | None = None
    dismiss: bool = False
    note: str | None = None


class DashboardSummary(BaseModel):
    total_plays: int
    matched_plays: int
    unmatched_plays: int
    review_queue_size: int
    distinct_stations: int
    estimated_royalties: float
    currency: str


class RoyaltyByTrack(BaseModel):
    track_id: uuid.UUID
    title: str
    plays: int
    estimated_royalties: float


class TrendPoint(BaseModel):
    date: str
    plays: int
    royalties: float
