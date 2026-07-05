"""Application configuration loaded from environment variables.

All settings have safe local-dev defaults so the stack boots with ``docker
compose up`` even before real credentials are supplied. Production overrides
come from the environment / Supabase / cloud secrets.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- App ---
    app_name: str = "Ghana Royalty Tracker"
    environment: str = Field(default="development")
    debug: bool = Field(default=True)
    api_v1_prefix: str = "/api/v1"

    # --- Security / Auth ---
    secret_key: str = Field(default="dev-insecure-change-me")
    access_token_expire_minutes: int = 60 * 24
    jwt_algorithm: str = "HS256"

    # --- Database ---
    # Sync URL used by Alembic + Celery workers; async URL used by FastAPI.
    database_url: str = Field(
        default="postgresql+psycopg2://royalty:royalty@localhost:5432/royalty"
    )
    async_database_url: str = Field(
        default="postgresql+asyncpg://royalty:royalty@localhost:5432/royalty"
    )

    # --- Redis / queues ---
    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")

    # --- Object storage (Supabase Storage / S3-compatible) ---
    storage_provider: str = Field(default="local")  # local | s3 | supabase
    storage_bucket: str = Field(default="royalty-audio")
    storage_local_dir: str = Field(default="/data/audio")
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    supabase_url: str | None = None
    supabase_service_key: str | None = None

    # --- Fingerprinting ---
    fpcalc_path: str = Field(default="fpcalc")  # chromaprint binary
    acoustid_api_key: str | None = None
    recorder_snippet_seconds: int = 12
    fingerprint_match_threshold: float = 0.15  # max acceptable fp distance

    # --- Matching engine ---
    artist_fuzzy_threshold: int = 82  # rapidfuzz score 0-100
    auto_confirm_confidence: float = 0.90
    review_confidence_floor: float = 0.55

    # --- Streaming platform APIs ---
    spotify_client_id: str | None = None
    spotify_client_secret: str | None = None
    audiomack_api_key: str | None = None
    boomplay_api_key: str | None = None

    # --- Royalty economics (GHS per play, indicative defaults) ---
    default_radio_rate_ghs: float = 0.35
    default_stream_rate_ghs: float = 0.012
    currency: str = "GHS"

    # --- CORS ---
    cors_origins: str = Field(default="http://localhost:3000,http://localhost:8000")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @field_validator("database_url")
    @classmethod
    def _coerce_sync_driver(cls, v: str) -> str:
        # Render/Supabase/Heroku hand out bare postgres:// URLs; pin psycopg2.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg2://" + v[len("postgresql://") :]
        return v

    @field_validator("async_database_url")
    @classmethod
    def _coerce_async_driver(cls, v: str) -> str:
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            v = "postgresql+asyncpg://" + v[len("postgresql://") :]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
