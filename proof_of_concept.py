"""M1 PoC — single-point location injection on iOS 17+/26.

Run (one terminal, with sudo):
    sudo .venv/bin/python proof_of_concept.py 39.9042 116.4074

The script auto-launches `pymobiledevice3 remote tunneld` as a subprocess
(it needs root for the lockdown tunnel utun device), waits for it to be
ready, then injects the location. Tunneld is killed on exit.

Tested with pymobiledevice3 9.12.x.
"""
from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
import time
from contextlib import asynccontextmanager

import requests

from pymobiledevice3.exceptions import TunneldConnectionError
from pymobiledevice3.tunneld.api import (
    TUNNELD_DEFAULT_ADDRESS,
    get_tunneld_devices,
)
from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation


TUNNELD_URL = f"http://{TUNNELD_DEFAULT_ADDRESS[0]}:{TUNNELD_DEFAULT_ADDRESS[1]}"


def _tunneld_alive() -> bool:
    try:
        requests.get(TUNNELD_URL, timeout=0.5)
        return True
    except requests.RequestException:
        return False


@asynccontextmanager
async def ensure_tunneld():
    """Yield once tunneld is reachable; spawn one if needed and we're root."""
    if _tunneld_alive():
        print("tunneld already running, reusing it")
        yield None
        return

    if os.geteuid() != 0:
        sys.exit(
            "tunneld is not running and we're not root.\n"
            "  re-run with sudo, or start tunneld manually:\n"
            "    sudo .venv/bin/python -m pymobiledevice3 remote tunneld"
        )

    print("starting tunneld subprocess (root)...")
    proc = subprocess.Popen(
        [sys.executable, "-m", "pymobiledevice3", "remote", "tunneld"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )

    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if _tunneld_alive():
            break
        if proc.poll() is not None:
            sys.exit(f"tunneld exited with {proc.returncode}")
        await asyncio.sleep(0.3)
    else:
        os.killpg(proc.pid, signal.SIGTERM)
        sys.exit("tunneld did not become ready within 15s")

    print("tunneld up.")
    try:
        yield proc
    finally:
        print("stopping tunneld...")
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


async def wait_for_device(timeout: float = 10.0):
    """Tunneld may take a moment to discover the device after starting."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            rsds = await get_tunneld_devices(TUNNELD_DEFAULT_ADDRESS)
        except TunneldConnectionError:
            rsds = []
        if rsds:
            return rsds[0]
        await asyncio.sleep(0.5)
    sys.exit(
        "no devices found via tunneld within 10s.\n"
        "  - is the iPhone plugged in (or wifi-sync-paired)?\n"
        "  - is it trusted by this Mac?\n"
        "  - is Developer Mode enabled on the device?"
    )


async def main(lat: float, lon: float) -> None:
    async with ensure_tunneld():
        rsd = await wait_for_device()
        print(f"using udid={rsd.udid}")
        async with DvtProvider(rsd) as dvt, LocationSimulation(dvt) as sim:
            await sim.set(lat, lon)
            print(f"set ({lat}, {lon}) — Ctrl+C to clear.")
            try:
                await asyncio.Event().wait()
            except (KeyboardInterrupt, asyncio.CancelledError):
                pass
            finally:
                await sim.clear()
                print("cleared.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: proof_of_concept.py <lat> <lon>")
    try:
        asyncio.run(main(float(sys.argv[1]), float(sys.argv[2])))
    except KeyboardInterrupt:
        pass
