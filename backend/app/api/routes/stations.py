"""Station registration + listing (radio stream sources & streaming platforms)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, require_admin
from app.models.airplay import Station
from app.models.user import User
from app.schemas.airplay import StationCreate, StationRead

router = APIRouter()


@router.post("", response_model=StationRead, status_code=201)
async def create_station(
    payload: StationCreate, db: AsyncSession = Depends(get_db), _: User = Depends(require_admin)
) -> Station:
    station = Station(**payload.model_dump())
    db.add(station)
    await db.commit()
    await db.refresh(station)
    return station


@router.get("", response_model=list[StationRead])
async def list_stations(db: AsyncSession = Depends(get_db)) -> list[Station]:
    return list((await db.execute(select(Station).order_by(Station.name))).scalars().all())
