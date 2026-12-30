"""Arm specs module: what is an arm made of, and how far can each joint turn? It only reads files, so it never opens a port."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import Field, model_validator

from rp import calibration, checks
from rp.calibration import Ruler
from rp.checks import Check
from rp.profile import Profile, Role, Strict, explain

FOLDER = Path(__file__).parent / "arms"
LAST_STEP = 4095  # a motor counts from 0 to 4095 in one turn; LeRobot 0.7.0 divides by it too

Place = tuple[float, float, float]
Turn = tuple[float, float, float, float]


class WrongSpec(Exception):
    """A spec file cannot be used. Says which file, and why."""

    def __init__(self, file: Path, detail: str) -> None:
        super().__init__(detail)
        self.problem = f"Problem in src/rp/arms/{file.name}"


class Fact(Strict):
    name: str
    value: str
    about: str
    source: str


class Joint(Strict):
    motor: str
    name: str
    moves: str
    model: tuple[float, float]  # degrees, lowest and highest
    source: str
    full_turn: bool = False  # LeRobot does not measure this joint
    only: Role | None = None  # None: both arms have it


class Part(Strict):
    name: str
    shape: str
    motor: str | None = None
    motor_shape: str | None = None
    at: Place
    turn: Turn
    axis: Place
    pose: float
    apart: Place
    motor_apart: Place = (0, 0, 0)
    only: Role | None = None


class Extra(Strict):
    """Something an arm needs that has no 3D shape."""
    name: str
    icon: Literal["board", "power", "cable", "clamp"]
    count: Annotated[int, Field(ge=1)]
    size: tuple[float, float] | None = None  # millimetres
    about: str
    source: str


class Spec(Strict):
    name: str
    facts: list[Fact]
    sensors: list[Fact]
    joints: Annotated[list[Joint], Field(min_length=1)]
    parts: list[Part]
    extras: list[Extra] = []
    sources: dict[str, str]

    @model_validator(mode="after")
    def names_exist(self) -> Spec:
        used = {item.source for item in [*self.facts, *self.sensors, *self.joints, *self.extras]}
        if missing := used - set(self.sources):
            raise ValueError(f"these sources are not in the list of sources: {', '.join(sorted(missing))}")
        if unknown := {p.motor for p in self.parts if p.motor} - {j.motor for j in self.joints}:
            raise ValueError(f"these motors have no joint: {', '.join(sorted(unknown))}")
        for role in Role:
            motors = [j.motor for j in self.joints if j.only in (None, role)]
            if twice := {m for m in motors if motors.count(m) > 1}:
                raise ValueError(f"the {role} has these motors twice: {', '.join(sorted(twice))}. Add `only` to each")
        return self

    def of(self, role: Role) -> Spec:
        """The spec of one arm, without what only the other arm has."""
        return self.model_copy(update={"joints": [j for j in self.joints if j.only in (None, role)],
                                       "parts": [p for p in self.parts if p.only in (None, role)]})

    @property
    def contents(self) -> list[str]:
        """Everything one arm is made of, in words."""
        return [*(p.name for p in self.parts), f"{len(self.joints)} servomotors",
                *(e.name if e.count == 1 else f"{e.count} x {e.name}" for e in self.extras)]


@dataclass(frozen=True)
class Limit:
    """How far one joint can turn, in whole degrees from one end to the other."""
    number: int
    joint: Joint
    model: int
    measured: int | None
    check: Check


@dataclass(frozen=True)
class ArmSpecs:
    role: Role
    type: str
    spec: Spec
    calibration: Check
    limits: list[Limit]


def load(type_of_arm: str) -> Spec:
    file = FOLDER / f"{type_of_arm}.yaml"
    if not file.exists():
        known = ", ".join(sorted(f.stem for f in FOLDER.glob("*.yaml")))
        raise ValueError(f"there is no spec file for an arm of the type '{type_of_arm}'. There is one for: {known}")
    try:
        return Spec.model_validate(yaml.safe_load(file.read_text()))
    except yaml.YAMLError as error:
        raise WrongSpec(file, str(error)) from error
    except ValueError as error:
        raise WrongSpec(file, explain(error)) from error


def compare(robot: Profile) -> list[ArmSpecs]:
    """Both arms: the spec beside what the calibration measured. Raises ValueError if a type of arm has no spec file, WrongSpec if the file has a mistake."""
    files = calibration.files(robot)
    return [_arm(role, robot.arms.of(role).type.removesuffix(f"_{role}"), files[role]) for role in Role]


def _arm(role: Role, type_of_arm: str, file: Path) -> ArmSpecs:
    spec = load(type_of_arm).of(role)
    ruler, damage = None, ""
    try:
        ruler = calibration.load(file)
    except ValueError as error:
        damage = str(error)
    limits = []
    for number, joint in enumerate(spec.joints, 1):
        model, measured = round(joint.model[1] - joint.model[0]), _measured(joint, ruler)
        limits.append(Limit(number, joint, model, measured, checks.joint_limit(joint.name, joint.model, measured, joint.full_turn, role)))
    return ArmSpecs(role, type_of_arm, spec, checks.calibration_file(role, ruler, file, damage), limits)


def _measured(joint: Joint, ruler: Ruler | None) -> int | None:
    if ruler is None or joint.full_turn or joint.motor not in ruler:
        return None
    _, lowest, highest = ruler[joint.motor]
    return round((highest - lowest) * 360 / LAST_STEP)
