"""FastAPI application factory + OpenAPI metadata."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from app.api.router import api_router
from app.config import settings

DESCRIPTION = """
**Ghana Music Airplay & Royalty Tracking Platform**

Track where Ghanaian songs are played (radio + streaming), match each play to
the correct artist / rights-holder with confidence scoring and a manual-review
queue, and surface the royalties owed — with exportable statements for GHAMRO
or direct negotiation.

Roles: `admin` (full control), `reviewer` (ingest + resolve matches),
`artist` (own dashboard + statements).
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Migrations run out-of-band (alembic). Nothing to warm up here yet.
    yield


app = FastAPI(
    title=settings.app_name,
    description=DESCRIPTION,
    version="0.1.0",
    default_response_class=ORJSONResponse,
    lifespan=lifespan,
    openapi_url=f"{settings.api_v1_prefix}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {"service": settings.app_name, "docs": "/docs", "version": "0.1.0"}
