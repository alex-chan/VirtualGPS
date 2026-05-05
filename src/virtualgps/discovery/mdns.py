"""Bonjour/mDNS broadcast for `_virtualgps._tcp`.

TXT keys:
  v   = protocol version
  fp  = cert SHA-256 hex (no colons), helps client pre-pin
  tls = "1" or "0"
"""
from __future__ import annotations

import socket
from typing import Optional

from zeroconf import IPVersion, ServiceInfo
from zeroconf.asyncio import AsyncZeroconf

SERVICE_TYPE = "_virtualgps._tcp.local."


def _primary_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def _instance_name() -> str:
    short = socket.gethostname().split(".")[0]
    return f"VirtualGPS on {short}.{SERVICE_TYPE}"


def build_service_info(port: int, fp_hex: Optional[str], tls: bool) -> ServiceInfo:
    short = socket.gethostname().split(".")[0]
    server = f"{short}.local."
    props: dict[bytes, bytes] = {b"v": b"1", b"tls": b"1" if tls else b"0"}
    if fp_hex:
        props[b"fp"] = fp_hex.encode()
    return ServiceInfo(
        type_=SERVICE_TYPE,
        name=_instance_name(),
        port=port,
        addresses=[socket.inet_aton(_primary_ip())],
        properties=props,
        server=server,
    )


class MDNSBroadcaster:
    def __init__(self, port: int, fp_hex: Optional[str], tls: bool) -> None:
        self._info = build_service_info(port, fp_hex, tls)
        self._zc: Optional[AsyncZeroconf] = None

    async def start(self) -> None:
        self._zc = AsyncZeroconf(ip_version=IPVersion.V4Only)
        await self._zc.async_register_service(self._info)

    async def stop(self) -> None:
        if self._zc is None:
            return
        try:
            await self._zc.async_unregister_service(self._info)
        finally:
            await self._zc.async_close()
            self._zc = None
