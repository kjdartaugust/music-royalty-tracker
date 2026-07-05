"""Catalog schemas: artists, rights-holders, tracks, contributors."""
from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import ContributorRole


class ArtistCreate(BaseModel):
    name: str
    aliases: str | None = None
    country: str = "GH"
    ghamro_member_id: str | None = None


class ArtistRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    normalized_name: str
    aliases: str | None
    country: str
    ghamro_member_id: str | None


class RightsHolderCreate(BaseModel):
    name: str
    kind: str = "artist"
    payout_reference: str | None = None
    artist_id: uuid.UUID | None = None


class RightsHolderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: str
    payout_reference: str | None
    artist_id: uuid.UUID | None


class ContributorInput(BaseModel):
    rights_holder_id: uuid.UUID
    artist_id: uuid.UUID | None = None
    role: ContributorRole
    split_percent: float = Field(ge=0, le=100)
    disputed: bool = False


class ContributorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rights_holder_id: uuid.UUID
    artist_id: uuid.UUID | None
    role: ContributorRole
    split_percent: float
    disputed: bool


class TrackCreate(BaseModel):
    title: str
    primary_artist_name: str
    isrc: str | None = None
    duration_seconds: int | None = None
    release_year: int | None = None
    spotify_id: str | None = None
    audiomack_id: str | None = None
    boomplay_id: str | None = None
    contributors: list[ContributorInput] = Field(default_factory=list)


class TrackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    primary_artist_name: str
    isrc: str | None
    duration_seconds: int | None
    release_year: int | None
    contributors: list[ContributorRead] = Field(default_factory=list)
