"""Airplay + ingest schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import PlayMatchStatus, SourceType


class StationCreate(BaseModel):
    name: str
    source_type: SourceType = SourceType.radio
    stream_url: str | None = None
    platform: str | None = None
    city: str | None = None
    region: str | None = None
    country: str = "GH"
    latitude: float | None = None
    longitude: float | None = None


class StationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    source_type: SourceType
    stream_url: str | None
    platform: str | None
    city: str | None
    region: str | None
    country: str
    is_active: bool


class PlayRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    station_id: uuid.UUID
    track_id: uuid.UUID | None
    source_type: SourceType
    played_at: datetime
    play_count: int
    match_status: PlayMatchStatus
    match_confidence: float | None
    detected_title: str | None
    detected_artist: str | None
    fingerprint_distance: float | None


class RadioIngest(BaseModel):
    """A fingerprinted radio detection sent by a recorder worker."""

    station_id: uuid.UUID
    played_at: datetime
    fp_hash: str = Field(description="Chromaprint fingerprint (base64) of the snippet")
    duration_seconds: int | None = None
    detected_title: str | None = None
    detected_artist: str | None = None
    audio_snippet_uri: str | None = None


class StreamPlayIngest(BaseModel):
    """A batch play-count row pulled from a streaming platform."""

    station_id: uuid.UUID
    played_at: datetime
    play_count: int = 1
    platform: str
    external_track_id: str | None = None
    detected_title: str | None = None
    detected_artist: str | None = None


class IngestResult(BaseModel):
    play_id: uuid.UUID
    match_status: PlayMatchStatus
    match_confidence: float | None
    matched_track_id: uuid.UUID | None
