"""Pairing payload + QR rendering. The QR encodes a `virtualgps://pair?d=...`
URL whose payload is base64-url(json{endpoints, token, fp}). iOS App registers
the URL scheme and can therefore pair via QR scan or shared link."""
from __future__ import annotations

import base64
import io
import json
import socket
from dataclasses import dataclass

import qrcode


@dataclass
class PairingPayload:
    endpoints: list[str]
    token: str
    fp: str          # cert SHA-256 hex (no colons)
    version: int = 1

    def to_dict(self) -> dict:
        return {"v": self.version, "endpoints": self.endpoints, "token": self.token, "fp": self.fp}


def encode_url(p: PairingPayload) -> str:
    raw = json.dumps(p.to_dict(), separators=(",", ":")).encode()
    b64 = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"virtualgps://pair?d={b64}"


def render_qr_ascii(url: str) -> str:
    qr = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=True)
    return buf.getvalue()


def discover_local_endpoints(port: int, scheme: str = "https") -> list[str]:
    """Return likely-reachable endpoint URLs: hostname.local + all non-loopback IPs
    reported for this host (covers LAN + Tailscale's 100.x in most cases)."""
    out: list[str] = []
    hostname = socket.gethostname()
    short = hostname.split(".")[0]
    out.append(f"{scheme}://{short}.local:{port}")
    try:
        _, _, ips = socket.gethostbyname_ex(hostname)
    except socket.gaierror:
        ips = []
    for ip in ips:
        if ip.startswith("127.") or ip == "::1":
            continue
        out.append(f"{scheme}://{ip}:{port}")
    # de-dup, preserve order
    seen = set()
    uniq = []
    for e in out:
        if e not in seen:
            seen.add(e)
            uniq.append(e)
    return uniq
