"""Database engines and session factories.

Engines are created lazily (on first access) so that merely importing the ORM
models does not require a database driver to be installed — this keeps pure
unit tests dependency-light. We expose both a sync engine (Alembic, Celery,
seed) and an async engine (FastAPI) over the same Postgres database.

``sync_engine``, ``async_engine``, ``SyncSessionLocal`` and ``AsyncSessionLocal``
are resolved lazily via module ``__getattr__`` (PEP 562).
"""
from __future__ import annotations

from collections.abc import AsyncGenerator, Generator
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


@lru_cache
def _sync_engine():
    return create_engine(settings.database_url, pool_pre_ping=True, future=True)


def _prep_async_url(url: str) -> tuple[str, dict]:
    """Make a libpq-style URL safe for SQLAlchemy's asyncpg dialect.

    asyncpg rejects libpq ``sslmode``/``channel_binding`` query params (as handed
    out by Neon/Supabase). Strip them and pass ``ssl=True`` via connect_args when
    TLS is implied.

    Neon/Supabase *pooled* endpoints (``-pooler`` host, PgBouncer in transaction
    mode) break asyncpg's named prepared statements — the API would raise
    ``prepared statement "__asyncpg_..." already exists``. Disable both the
    asyncpg statement cache (``statement_cache_size=0`` connect arg) and the
    SQLAlchemy dialect's prepared-statement cache (``prepared_statement_cache_size=0``
    URL param) so pooled connection strings work unchanged.

    Returns (clean_url, connect_args).
    """
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    connect_args: dict = {}
    host = parts.hostname or ""
    tls_implied = sslmode not in (None, "disable", "allow") or host.endswith(
        (".neon.tech", ".supabase.co", ".supabase.com")
    )
    if tls_implied:
        connect_args["ssl"] = True
    pooled = "-pooler" in host or query.pop("pgbouncer", None) in ("true", "1")
    if pooled:
        connect_args["statement_cache_size"] = 0
        query["prepared_statement_cache_size"] = "0"
    clean = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )
    return clean, connect_args


@lru_cache
def _async_engine():
    url, connect_args = _prep_async_url(settings.async_database_url)
    return create_async_engine(
        url, pool_pre_ping=True, future=True, connect_args=connect_args
    )


@lru_cache
def _sync_sessionmaker():
    return sessionmaker(bind=_sync_engine(), autoflush=False, autocommit=False, class_=Session)


@lru_cache
def _async_sessionmaker():
    return async_sessionmaker(
        bind=_async_engine(), expire_on_commit=False, class_=AsyncSession
    )


def __getattr__(name: str):  # PEP 562 lazy module attributes
    if name == "sync_engine":
        return _sync_engine()
    if name == "async_engine":
        return _async_engine()
    if name == "SyncSessionLocal":
        return _sync_sessionmaker()
    if name == "AsyncSessionLocal":
        return _async_sessionmaker()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def get_sync_session() -> Generator[Session, None, None]:
    session = _sync_sessionmaker()()
    try:
        yield session
    finally:
        session.close()


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    async with _async_sessionmaker()() as session:
        yield session
