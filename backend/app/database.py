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


@lru_cache
def _async_engine():
    return create_async_engine(settings.async_database_url, pool_pre_ping=True, future=True)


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
