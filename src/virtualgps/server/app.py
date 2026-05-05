"""FastAPI app factory + lifespan: tunneld + DeviceManager + mDNS."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI

from ..device.manager import DeviceManager
from ..discovery.mdns import MDNSBroadcaster
from ..tunnel.runner import ensure_tunneld
from .routes import router


def create_app(port: int, fp_hex: Optional[str], tls: bool, mdns: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with ensure_tunneld() as proc:
            app.state.tunneld_proc = proc
            app.state.devices = DeviceManager()
            broadcaster = MDNSBroadcaster(port, fp_hex, tls) if mdns else None
            if broadcaster:
                try:
                    await broadcaster.start()
                except Exception as e:
                    # mDNS failure shouldn't block the daemon
                    print(f"[mdns] failed to start: {e}")
                    broadcaster = None
            try:
                yield
            finally:
                if broadcaster:
                    try:
                        await broadcaster.stop()
                    except Exception:
                        pass
                await app.state.devices.shutdown()

    app = FastAPI(title="VirtualGPS", version="0.0.1", lifespan=lifespan)
    app.include_router(router, prefix="/v1")
    return app
