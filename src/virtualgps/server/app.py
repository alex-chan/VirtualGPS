"""FastAPI app + lifespan: ensures tunneld is up and a DeviceManager exists."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from ..device.manager import DeviceManager
from ..tunnel.runner import ensure_tunneld
from .routes import router


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with ensure_tunneld() as proc:
            app.state.tunneld_proc = proc
            app.state.devices = DeviceManager()
            try:
                yield
            finally:
                await app.state.devices.shutdown()

    app = FastAPI(title="VirtualGPS", version="0.0.1", lifespan=lifespan)
    app.include_router(router, prefix="/v1")
    return app
