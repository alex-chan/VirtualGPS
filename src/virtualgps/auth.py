"""Bearer-token auth. Token is generated on first daemon run and printed once."""
from __future__ import annotations

import json
import secrets
from pathlib import Path

from fastapi import Header, HTTPException, status

from ._fsutil import chown_to_invoker
from .config import CONFIG_DIR

AUTH_PATH = CONFIG_DIR / "auth.json"


def load_or_create() -> str:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    chown_to_invoker(CONFIG_DIR)
    if AUTH_PATH.exists():
        return json.loads(AUTH_PATH.read_text())["token"]
    token = "vgps_" + secrets.token_urlsafe(32)
    AUTH_PATH.write_text(json.dumps({"token": token}))
    AUTH_PATH.chmod(0o600)
    chown_to_invoker(AUTH_PATH)
    return token


def get_token() -> str | None:
    if not AUTH_PATH.exists():
        return None
    return json.loads(AUTH_PATH.read_text())["token"]


def require_bearer(authorization: str | None = Header(default=None)) -> None:
    expected = get_token()
    if expected is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "no token configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer")
    if not secrets.compare_digest(authorization.removeprefix("Bearer "), expected):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "bad token")
