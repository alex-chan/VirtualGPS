"""Persistent per-device DVT/LocationSimulation sessions for the daemon."""
from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from typing import Optional

from pymobiledevice3.tunneld.api import (
    TUNNELD_DEFAULT_ADDRESS,
    get_tunneld_devices,
    get_tunneld_device_by_udid,
)
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation


class DeviceManager:
    def __init__(self) -> None:
        self._stacks: dict[str, AsyncExitStack] = {}
        self._sims: dict[str, LocationSimulation] = {}
        self._lock = asyncio.Lock()

    async def list_udids(self) -> list[str]:
        rsds = await get_tunneld_devices(TUNNELD_DEFAULT_ADDRESS)
        return [r.udid for r in rsds]

    async def _resolve_udid(self, udid: Optional[str]) -> str:
        if udid:
            rsd = await get_tunneld_device_by_udid(udid, TUNNELD_DEFAULT_ADDRESS)
            if rsd is None:
                raise LookupError(f"udid {udid} not found")
            return udid
        rsds = await get_tunneld_devices(TUNNELD_DEFAULT_ADDRESS)
        if not rsds:
            raise LookupError("no devices via tunneld")
        if len(rsds) > 1:
            raise LookupError(
                f"multiple devices, must specify udid: {[r.udid for r in rsds]}"
            )
        return rsds[0].udid

    async def sim_for(self, udid: Optional[str]) -> LocationSimulation:
        udid = await self._resolve_udid(udid)
        async with self._lock:
            if udid in self._sims:
                return self._sims[udid]
            rsd = await get_tunneld_device_by_udid(udid, TUNNELD_DEFAULT_ADDRESS)
            if rsd is None:
                raise LookupError(f"udid {udid} disappeared from tunneld")
            stack = AsyncExitStack()
            await stack.__aenter__()
            try:
                dvt = await stack.enter_async_context(DvtProvider(rsd))
                sim = await stack.enter_async_context(LocationSimulation(dvt))
            except BaseException:
                await stack.aclose()
                raise
            self._stacks[udid] = stack
            self._sims[udid] = sim
            return sim

    async def drop(self, udid: str) -> None:
        async with self._lock:
            stack = self._stacks.pop(udid, None)
            self._sims.pop(udid, None)
        if stack is not None:
            await stack.aclose()

    async def shutdown(self) -> None:
        async with self._lock:
            stacks = list(self._stacks.values())
            self._stacks.clear()
            self._sims.clear()
        for s in stacks:
            try:
                await s.aclose()
            except Exception:
                pass
