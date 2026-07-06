"""Auth + user schemas."""
from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.base import UserRole


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = None
    role: UserRole = UserRole.artist
    artist_id: uuid.UUID | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # ``str`` (not ``EmailStr``): this is a read model serializing addresses
    # already stored/validated on input. Re-validating on output would reject
    # legitimate internal accounts on reserved special-use TLDs (e.g. the
    # seeded ``@royalty.local`` service users), 500-ing GET /auth/me.
    email: str
    full_name: str | None
    role: UserRole
    is_active: bool
    artist_id: uuid.UUID | None
