"""/v1/* endpoints. Route engine + WS stream land in M7/M8."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..auth import require_bearer

router = APIRouter(dependencies=[Depends(require_bearer)])


class LocationIn(BaseModel):
    udid: Optional[str] = None
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)


class ClearIn(BaseModel):
    udid: Optional[str] = None


@router.get("/ping")
async def ping() -> dict:
    return {"ok": True}


@router.get("/devices")
async def devices(request: Request) -> dict:
    udids = await request.app.state.devices.list_udids()
    return {"devices": [{"udid": u} for u in udids]}


@router.post("/location")
async def set_location(body: LocationIn, request: Request) -> dict:
    try:
        sim = await request.app.state.devices.sim_for(body.udid)
    except LookupError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e))
    await sim.set(body.lat, body.lon)
    return {"ok": True, "lat": body.lat, "lon": body.lon}


@router.post("/clear")
async def clear(body: ClearIn, request: Request) -> dict:
    try:
        sim = await request.app.state.devices.sim_for(body.udid)
    except LookupError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e))
    await sim.clear()
    return {"ok": True}
