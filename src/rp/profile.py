"""The profile file describes one robot. A wrong file stops here, before it reaches an arm."""
from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, PositiveFloat


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in the file is an error, not silently ignored


class Arm(Strict):
    type: str
    usb_serial: str | None = None
    calibration: str


class Arms(Strict):
    leader: Arm
    follower: Arm


class Camera(Strict):
    source: str
    device: str
    width: int
    height: int
    fps: int


class Task(Strict):
    name: str
    instruction: str
    dataset: str


class Budget(Strict):
    max_run_usd: PositiveFloat | None = None


class Profile(Strict):
    name: str
    arms: Arms
    cameras: dict[str, Camera | None]
    task: Task
    budget: Budget = Budget()


def load(folder: Path, name: str) -> Profile:
    return Profile.model_validate(yaml.safe_load((folder / f"{name}.yaml").read_text()))
