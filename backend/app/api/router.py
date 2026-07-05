"""Aggregate API router mounted under the versioned prefix."""
from fastapi import APIRouter

from app.api.routes import (
    auth,
    catalog,
    dashboard,
    ingest,
    plays,
    reviews,
    royalties,
    stations,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(catalog.router, prefix="/catalog", tags=["catalog"])
api_router.include_router(stations.router, prefix="/stations", tags=["stations"])
api_router.include_router(ingest.router, prefix="/ingest", tags=["ingest"])
api_router.include_router(plays.router, prefix="/plays", tags=["plays"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["review-queue"])
api_router.include_router(royalties.router, prefix="/royalties", tags=["royalties"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
