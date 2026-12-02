"""Hard 10 GB disk cap: every stage checks (current usage + projected output) before writing."""
from __future__ import annotations

import os
from pathlib import Path

from .config import JAVA_HOME, ROOT

GB = 1024**3


def du(path: Path) -> int:
    total = 0
    for dirpath, _, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(dirpath, f)).st_blocks * 512
            except OSError:
                pass
    return total


def usage() -> dict:
    java = Path(JAVA_HOME).resolve()
    parts = {"project": du(ROOT), "java": du(java) if java.exists() else 0}
    parts["total"] = sum(parts.values())
    return parts


def check(cfg: dict, projected_bytes: int = 0, stage: str = "") -> dict:
    u = usage()
    cap = cfg["disk_budget_gb"] * GB
    after = u["total"] + projected_bytes
    msg = (f"[budget] {stage}: using {u['total']/GB:.2f} GB, +{projected_bytes/GB:.2f} GB projected "
           f"= {after/GB:.2f} / {cfg['disk_budget_gb']:.0f} GB")
    print(msg)
    if after > cap:
        raise SystemExit(msg + "  -> over budget, lower data.n_missions in config.yaml")
    return u
