"""Settings from .env, read when they are needed."""
from __future__ import annotations

import os
from pathlib import Path


def root() -> Path:
    return Path(os.environ.get("RP_ROOT", "/app"))


def robot_name() -> str:
    return os.environ.get("RP_ROBOT") or "so100-fc"


def tax() -> float:
    return float(os.environ.get("TAX_PERCENT") or 0)
