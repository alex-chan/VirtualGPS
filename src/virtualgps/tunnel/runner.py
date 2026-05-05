"""Auto-launch & health-check pymobiledevice3's `remote tunneld`."""
from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from typing import Optional

import requests

from pymobiledevice3.tunneld.api import TUNNELD_DEFAULT_ADDRESS

TUNNELD_URL = f"http://{TUNNELD_DEFAULT_ADDRESS[0]}:{TUNNELD_DEFAULT_ADDRESS[1]}"


def tunneld_alive() -> bool:
    try:
        requests.get(TUNNELD_URL, timeout=0.5)
        return True
    except requests.RequestException:
        return False


@asynccontextmanager
async def ensure_tunneld(startup_timeout: float = 15.0):
    """Yield (proc | None). Reuses an existing tunneld if reachable;
    otherwise spawns one (requires root)."""
    if tunneld_alive():
        yield None
        return

    if os.geteuid() != 0:
        raise RuntimeError(
            "tunneld is not running and this process is not root. "
            "Re-run with sudo, or start tunneld separately."
        )

    proc = subprocess.Popen(
        [sys.executable, "-m", "pymobiledevice3", "remote", "tunneld"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )

    deadline = time.monotonic() + startup_timeout
    while time.monotonic() < deadline:
        if tunneld_alive():
            break
        if proc.poll() is not None:
            raise RuntimeError(f"tunneld exited with code {proc.returncode}")
        await asyncio.sleep(0.3)
    else:
        _kill(proc)
        raise RuntimeError(f"tunneld did not become ready within {startup_timeout}s")

    try:
        yield proc
    finally:
        _kill(proc)


def _kill(proc: Optional[subprocess.Popen]) -> None:
    if proc is None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=5)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
