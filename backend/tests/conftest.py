"""Shared fixtures for DB-backed integration tests.

Heavy imports (FastAPI app, jose, httpx, asyncpg) are done lazily inside
fixtures so pure-logic test modules can be collected and run without the full
dependency set or a database. Integration tests skip when Postgres is
unavailable.
"""
from __future__ import annotations

import pytest
import pytest_asyncio


async def _db_available() -> bool:
    from sqlalchemy import text

    from app.database import async_engine

    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@pytest_asyncio.fixture(scope="session")
async def _prepare_db():
    from app.database import Base, async_engine

    if not await _db_available():
        pytest.skip("Postgres not available for integration tests")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db(_prepare_db):
    from app.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def client(_prepare_db):
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def admin_user(db):
    from app.core.security import hash_password
    from app.models.base import UserRole
    from app.models.user import User

    user = User(
        email="admin@test.local",
        hashed_password=hash_password("admin-pass-123"),
        role=UserRole.admin,
        full_name="Admin",
    )
    db.add(user)
    await db.commit()
    return user


@pytest_asyncio.fixture
async def admin_token(client, admin_user) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "admin@test.local", "password": "admin-pass-123"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
def auth_headers(admin_token) -> dict:
    return {"Authorization": f"Bearer {admin_token}"}
