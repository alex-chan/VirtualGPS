"""Tiny helper to keep config files owned by the invoking (non-root) user
even when virtualgps runs under sudo."""
from __future__ import annotations

import os
from pathlib import Path


def _sudo_uid_gid() -> tuple[int, int] | None:
    if os.geteuid() != 0:
        return None
    uid = os.environ.get("SUDO_UID")
    gid = os.environ.get("SUDO_GID")
    if uid and gid:
        return int(uid), int(gid)
    return None


def chown_to_invoker(path: Path) -> None:
    target = _sudo_uid_gid()
    if target is None:
        return
    try:
        os.chown(path, target[0], target[1])
    except OSError:
        pass


def chown_tree_to_invoker(root: Path) -> None:
    target = _sudo_uid_gid()
    if target is None:
        return
    for p in [root, *root.rglob("*")]:
        try:
            os.chown(p, target[0], target[1])
        except OSError:
            pass
