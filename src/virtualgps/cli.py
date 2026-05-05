"""Top-level CLI. All commands are stubs except `set` / `clear` (M1)."""
from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich import print

from . import __version__
from .device.injector import set_location, clear_location, list_connected

app = typer.Typer(add_completion=False, help="VirtualGPS — iOS GPS injector")


@app.command()
def version() -> None:
    print(f"virtualgps {__version__}")


@app.command()
def devices() -> None:
    """List USB-connected iPhones."""
    for d in list_connected():
        print(d)


@app.command("set")
def set_cmd(
    lat: float = typer.Argument(...),
    lon: float = typer.Argument(...),
    udid: Optional[str] = typer.Option(None, "--udid"),
    hold: bool = typer.Option(True, "--hold/--no-hold", help="Keep tunnel open until Ctrl+C"),
) -> None:
    """Inject a single point. Needs sudo on iOS 17+/26 (lockdown tunnel)."""
    asyncio.run(set_location(lat, lon, udid=udid, hold=hold))


@app.command()
def clear(udid: Optional[str] = typer.Option(None, "--udid")) -> None:
    asyncio.run(clear_location(udid=udid))


@app.command()
def tunnel(udid: Optional[str] = typer.Option(None, "--udid")) -> None:
    """sudo helper — long-running lockdown tunnel (M2)."""
    raise typer.Exit("not implemented yet (M2)")


@app.command()
def daemon(bind: str = typer.Option("0.0.0.0:8765", "--bind")) -> None:
    """HTTPS API + mDNS (M3+)."""
    raise typer.Exit("not implemented yet (M3)")


@app.command()
def pair() -> None:
    """Show QR code for iOS app pairing (M5)."""
    raise typer.Exit("not implemented yet (M5)")


@app.command()
def route(
    file: str,
    speed: float = typer.Option(1.4, "--speed"),
    loop: bool = typer.Option(False, "--loop"),
    udid: Optional[str] = typer.Option(None, "--udid"),
) -> None:
    """Play a route file (M7)."""
    raise typer.Exit("not implemented yet (M7)")


@app.command()
def status(watch: bool = typer.Option(False, "--watch")) -> None:
    raise typer.Exit("not implemented yet (M3)")


@app.command()
def doctor() -> None:
    """Self-check: trust / tunnel / DDI cache / library version (M4)."""
    raise typer.Exit("not implemented yet (M4)")


if __name__ == "__main__":
    app()
