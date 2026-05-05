"""Top-level CLI."""
from __future__ import annotations

import asyncio
import os
import socket
from typing import Optional

import typer
import uvicorn
from rich import print
from rich.panel import Panel
from rich.table import Table

from . import __version__
from . import auth as auth_mod
from . import tls
from .device.injector import set_location, clear_location, list_connected
from .tunnel.runner import tunneld_alive, TUNNELD_URL

app = typer.Typer(add_completion=False, help="VirtualGPS — iOS GPS injector")


@app.command()
def version() -> None:
    print(f"virtualgps {__version__}")


@app.command()
def devices() -> None:
    """List devices currently exposed by tunneld."""
    if not tunneld_alive():
        print("[yellow]tunneld not running. start the daemon first (sudo virtualgps daemon).[/]")
        raise typer.Exit(1)
    for d in list_connected():
        print(d.udid)


@app.command("set")
def set_cmd(
    lat: float = typer.Argument(...),
    lon: float = typer.Argument(...),
    udid: Optional[str] = typer.Option(None, "--udid"),
    hold: bool = typer.Option(True, "--hold/--no-hold"),
) -> None:
    """One-shot single-point injection (uses an already-running tunneld)."""
    asyncio.run(set_location(lat, lon, udid=udid, hold=hold))


@app.command()
def clear(udid: Optional[str] = typer.Option(None, "--udid")) -> None:
    asyncio.run(clear_location(udid=udid))


@app.command()
def daemon(
    bind: str = typer.Option("0.0.0.0:8765", "--bind"),
    no_tls: bool = typer.Option(False, "--no-tls", help="HTTP (debug only)"),
) -> None:
    """Run the API daemon (auto-spawns tunneld; needs sudo on macOS)."""
    host, _, port = bind.rpartition(":")
    host = host or "0.0.0.0"
    port_i = int(port)

    token = auth_mod.load_or_create()
    cert, key = (None, None) if no_tls else tls.generate()
    fp = None if no_tls else tls.fingerprint_colon()

    proto = "http" if no_tls else "https"
    hostname = socket.gethostname()
    panel = Panel.fit(
        f"[bold]VirtualGPS daemon[/]\n\n"
        f"endpoint  : {proto}://{hostname}.local:{port_i}\n"
        f"            {proto}://127.0.0.1:{port_i}\n"
        f"token     : {token}\n"
        + (f"cert SHA256: {fp}\n" if fp else "")
        + "\nKeep this terminal open. Ctrl+C to stop."
    )
    print(panel)

    from .server.app import create_app

    uvicorn.run(
        create_app(port=port_i, fp_hex=tls.fingerprint() if not no_tls else None, tls=not no_tls),
        host=host,
        port=port_i,
        ssl_keyfile=str(key) if key else None,
        ssl_certfile=str(cert) if cert else None,
        log_level="info",
    )


@app.command()
def doctor() -> None:
    """Self-check: lib version, tunneld, devices, cert, token, DDI cache."""
    import importlib.metadata as md
    from pathlib import Path

    t = Table(title="virtualgps doctor", show_header=False)
    t.add_column("check"); t.add_column("status")

    def row(name: str, ok: bool, detail: str = "") -> None:
        mark = "[green]OK[/]" if ok else "[red]FAIL[/]"
        t.add_row(name, f"{mark}  {detail}")

    try:
        v = md.version("pymobiledevice3")
        row("pymobiledevice3", True, v)
    except Exception as e:
        row("pymobiledevice3", False, str(e))

    row("running as root", os.geteuid() == 0,
        "(needed to spawn tunneld)" if os.geteuid() != 0 else "")

    alive = tunneld_alive()
    row("tunneld reachable", alive, TUNNELD_URL)

    if alive:
        try:
            udids = asyncio.run(_list_via_tunneld())
            row("devices via tunneld", bool(udids),
                ", ".join(udids) if udids else "none — plug iPhone in")
        except Exception as e:
            row("devices via tunneld", False, str(e))

    row("token", auth_mod.AUTH_PATH.exists(), str(auth_mod.AUTH_PATH))
    row("cert", tls.CERT_PATH.exists(),
        tls.fingerprint_colon() if tls.CERT_PATH.exists() else "(will generate on `daemon`)")

    ddi_cache = Path.home() / "Library/Caches/pymobiledevice3"
    row("DDI cache dir", ddi_cache.exists(), str(ddi_cache))

    print(t)


async def _list_via_tunneld() -> list[str]:
    from pymobiledevice3.tunneld.api import TUNNELD_DEFAULT_ADDRESS, get_tunneld_devices
    rsds = await get_tunneld_devices(TUNNELD_DEFAULT_ADDRESS)
    return [r.udid for r in rsds]


@app.command()
def pair(
    port: int = typer.Option(8765, "--port"),
    rotate: bool = typer.Option(False, "--rotate", help="Generate a fresh token (revokes old)"),
    extra_host: list[str] = typer.Option(
        [], "--host", help="Additional endpoint host (repeatable), e.g. mac.tailxxx.ts.net"
    ),
) -> None:
    """Print a QR code that the iOS app can scan to pair."""
    from . import pairing

    if rotate:
        try:
            auth_mod.AUTH_PATH.unlink()
        except FileNotFoundError:
            pass
    token = auth_mod.load_or_create()
    tls.generate()
    fp_hex = tls.fingerprint()
    fp_pretty = tls.fingerprint_colon()

    endpoints = pairing.discover_local_endpoints(port)
    for h in extra_host:
        endpoints.append(f"https://{h}:{port}")

    payload = pairing.PairingPayload(endpoints=endpoints, token=token, fp=fp_hex)
    url = pairing.encode_url(payload)

    print(pairing.render_qr_ascii(url))
    print(Panel.fit(
        "Scan with the [bold]VirtualGPS[/] iOS app, or open this link on the device:\n"
        f"[dim]{url}[/]\n\n"
        + "endpoints :\n  " + "\n  ".join(endpoints) + "\n"
        + f"token     : {token}\n"
        + f"cert SHA256: {fp_pretty}"
    ))


@app.command()
def route(
    file: str,
    speed: float = typer.Option(1.4, "--speed"),
    loop: bool = typer.Option(False, "--loop"),
    udid: Optional[str] = typer.Option(None, "--udid"),
) -> None:
    raise typer.Exit("not implemented yet (M7)")


@app.command()
def status(watch: bool = typer.Option(False, "--watch")) -> None:
    raise typer.Exit("not implemented yet (M3+)")


if __name__ == "__main__":
    app()
