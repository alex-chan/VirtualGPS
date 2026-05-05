"""Thin wrapper over pymobiledevice3 LocationSimulation.

Relies on a separately-running tunneld:
    sudo .venv/bin/python -m pymobiledevice3 remote tunneld
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Optional

from pymobiledevice3.tunneld.api import (
    TUNNELD_DEFAULT_ADDRESS,
    get_tunneld_devices,
    get_tunneld_device_by_udid,
)
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation


@dataclass
class ConnectedDevice:
    udid: str


def list_connected() -> list[ConnectedDevice]:
    """Sync wrapper. Lists devices currently exposed by tunneld."""
    rsds = asyncio.run(get_tunneld_devices(TUNNELD_DEFAULT_ADDRESS))
    return [ConnectedDevice(udid=r.udid) for r in rsds]


async def _resolve_rsd(udid: Optional[str]):
    if udid:
        rsd = await get_tunneld_device_by_udid(udid, TUNNELD_DEFAULT_ADDRESS)
        if rsd is None:
            raise RuntimeError(f"udid {udid} not found in tunneld")
        return rsd
    rsds = await get_tunneld_devices(TUNNELD_DEFAULT_ADDRESS)
    if not rsds:
        raise RuntimeError(
            "no devices via tunneld — start it with:\n"
            "  sudo .venv/bin/python -m pymobiledevice3 remote tunneld"
        )
    if len(rsds) > 1:
        raise RuntimeError(f"multiple devices, pass --udid: {[r.udid for r in rsds]}")
    return rsds[0]


async def set_location(lat: float, lon: float, udid: Optional[str] = None, hold: bool = True) -> None:
    rsd = await _resolve_rsd(udid)
    async with DvtProvider(rsd) as dvt, LocationSimulation(dvt) as sim:
        await sim.set(lat, lon)
        print(f"[{rsd.udid}] set ({lat}, {lon})")
        if hold:
            try:
                await asyncio.Event().wait()
            except (KeyboardInterrupt, asyncio.CancelledError):
                pass
            finally:
                await sim.clear()
                print(f"[{rsd.udid}] cleared")


async def clear_location(udid: Optional[str] = None) -> None:
    rsd = await _resolve_rsd(udid)
    async with DvtProvider(rsd) as dvt, LocationSimulation(dvt) as sim:
        await sim.clear()
        print(f"[{rsd.udid}] cleared")
