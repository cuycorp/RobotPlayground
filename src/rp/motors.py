"""Motors module: opens a port and asks the motors to answer. It only reads, so no arm can move."""
from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from rp.calibration import Ruler

if TYPE_CHECKING:
    from lerobot.motors import SerialMotorsBus

# Motor numbers 1 to 6, from the base to the gripper, with LeRobot's names.
NAMES = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
MODEL = "sts3215"


@dataclass(frozen=True)
class Answer:
    id: int
    name: str
    volts: float | None  # None = the motor did not answer


def open_error(tty: str) -> int | None:
    """Open the port and close it again. None if it worked, otherwise the error number from Linux."""
    try:
        os.close(os.open(tty, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK))
    except OSError as error:
        return error.errno
    return None


def read(port: str) -> list[Answer]:
    """Ask all six motors for their voltage. Raises ConnectionError if the port cannot be opened."""
    with _open(port) as bus:
        return [Answer(i, name, _volts(bus, name)) for i, name in enumerate(NAMES, 1)]


def read_calibration(port: str) -> Ruler:
    """The numbers the motors hold now. Raises ConnectionError or RuntimeError if a motor does not answer."""
    with _open(port) as bus:
        return {name: (c.homing_offset, c.range_min, c.range_max) for name, c in bus.read_calibration().items()}


@contextmanager
def _open(port: str) -> Iterator[SerialMotorsBus]:
    from lerobot.motors import Motor, MotorNormMode, SerialMotorsBus  # slow to import

    bus = SerialMotorsBus(port, {name: Motor(i, MODEL, MotorNormMode.RANGE_M100_100) for i, name in enumerate(NAMES, 1)})
    # LeRobot's own check stops with an error if one motor is missing. We want to know which ones do answer.
    bus.connect(handshake=False)
    try:
        yield bus
    finally:
        bus.disconnect(disable_torque=False)  # turning the torque off would be a write, and a raised arm would fall


def _volts(bus, name: str) -> float | None:
    try:
        return bus.read("Present_Voltage", name, num_retry=2) / 10  # the motor counts in steps of 0.1 V
    except (ConnectionError, RuntimeError):
        return None
