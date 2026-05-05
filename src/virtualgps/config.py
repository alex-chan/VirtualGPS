"""Config loader — ~/.virtualgps/config.toml. Stub for M1, expanded in M3."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_DIR = Path.home() / ".virtualgps"
CONFIG_PATH = CONFIG_DIR / "config.toml"


@dataclass
class ServerCfg:
    bind: str = "0.0.0.0:8765"
    cert_path: str = "~/.virtualgps/cert.pem"
    key_path: str = "~/.virtualgps/key.pem"


@dataclass
class PairingCfg:
    token_ttl_h: int = 720
    pin_ttl_s: int = 300


@dataclass
class LocationCfg:
    default_h_accuracy: float = 8.0
    default_jitter_m: float = 2.0


@dataclass
class Config:
    server: ServerCfg = field(default_factory=ServerCfg)
    pairing: PairingCfg = field(default_factory=PairingCfg)
    location: LocationCfg = field(default_factory=LocationCfg)
    devices: dict[str, str] = field(default_factory=dict)


def load() -> Config:
    if not CONFIG_PATH.exists():
        return Config()
    raw = tomllib.loads(CONFIG_PATH.read_text())
    return Config(
        server=ServerCfg(**raw.get("server", {})),
        pairing=PairingCfg(**raw.get("pairing", {})),
        location=LocationCfg(**raw.get("location", {})),
        devices=raw.get("devices", {}),
    )
