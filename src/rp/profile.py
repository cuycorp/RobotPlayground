"""The profile file describes one robot. A wrong file stops here, before it reaches an arm."""
from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, PositiveFloat, PositiveInt, ValidationError, model_validator


class Role(StrEnum):
    leader = "leader"
    follower = "follower"

    @property
    def other(self) -> Role:
        return Role.follower if self is Role.leader else Role.leader

    @property
    def about(self) -> str:
        return "the arm you move by hand" if self is Role.leader else "the arm that does the work"

    @property
    def title(self) -> str:
        return f"{self.capitalize()}, {self.about}"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in the file is an error, not silently ignored


class Arm(Strict):
    type: str
    usb_serial: str | None = None
    calibration: str


class Follower(Arm):
    max_step_degrees: PositiveFloat | None = None  # the gripper counts in percent of its range, not degrees


class Arms(Strict):
    leader: Arm
    follower: Follower

    def of(self, role: Role) -> Arm:
        return getattr(self, role)

    @model_validator(mode="after")
    def two_adapters(self) -> Arms:
        if self.leader.usb_serial and self.leader.usb_serial == self.follower.usb_serial:
            raise ValueError("leader and follower have the same adapter; set one usb_serial to null")
        return self


class Camera(Strict):
    source: Literal["phone", "usb"]  # a phone is also checked on its USB cable
    device: str
    width: PositiveInt
    height: PositiveInt
    fps: PositiveInt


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

    @model_validator(mode="after")
    def equal_pictures(self) -> Profile:
        if len({(c.width, c.height) for c in self.cameras.values() if c}) > 1:
            raise ValueError("all cameras need the same size (width and height), because the policy ACT needs equal pictures")
        return self


def explain(error: ValueError) -> str:
    """The problem in one line per mistake, starting with the place in the file."""
    if not isinstance(error, ValidationError):
        return str(error)
    lines = []
    for e in error.errors():
        place = ".".join(str(part) for part in e["loc"])
        hint = "; put the number in quotes" if e["type"] == "string_type" and place.endswith("usb_serial") else ""
        lines.append(f"{place}: {e['msg']}{hint}")
    return "\n".join(lines)


def load(folder: Path, name: str) -> Profile:
    return _parse((folder / f"{name}.yaml").read_text())


def save_usb_serial(folder: Path, name: str, role: Role, serial: str) -> None:
    """Replace one value in the text of the file, so comments and layout stay as they are."""
    path = folder / f"{name}.yaml"
    text = path.read_text()
    value = yaml.compose(text, Loader=yaml.SafeLoader)
    for key in ("arms", role.value, "usb_serial"):
        value = next((v for k, v in value.value if k.value == key), None)
        if value is None:
            raise ValueError(f"{path} has no line '{key}' for the {role}; add 'usb_serial: null'")
    start, end = value.start_mark.index, value.end_mark.index
    space = " " if text[start - 1] == ":" else ""  # "usb_serial:" with nothing after it
    # Quotes matter: without them, a serial number made only of digits is read as a number.
    text = f'{text[:start]}{space}"{serial}"{text[end:]}'
    if _parse(text).arms.of(role).usb_serial != serial:
        raise ValueError(f"{path} was not changed: the new text would not load correctly")
    path.write_text(text)


def _parse(text: str) -> Profile:
    return Profile.model_validate(yaml.safe_load(text))
