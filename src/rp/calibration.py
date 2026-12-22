"""Calibration module: the file with the ruler of each arm. It finds and reads the files; only LeRobot writes them."""
from __future__ import annotations

import json
from pathlib import Path

from rp.profile import Profile, Role

# LeRobot keeps leader and follower files in separate folders, so both can have the same name.
FOLDERS = {Role.leader: "teleoperators/so_leader", Role.follower: "robots/so_follower"}

# Per joint: homing offset, lowest and highest number. These three are stored in the motors and in the file.
Ruler = dict[str, tuple[int, int, int]]


def root() -> Path:
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION  # slow to import

    return HF_LEROBOT_CALIBRATION


def files(robot: Profile) -> dict[Role, Path]:
    """Where the file of each arm is, or will be."""
    folder = root()
    return {role: folder / FOLDERS[role] / f"{robot.arms.of(role).calibration}.json" for role in Role}


def load(file: Path) -> Ruler | None:
    """None if there is no file. Raises ValueError if the file is damaged."""
    if not file.exists():
        return None
    try:
        return {name: (joint["homing_offset"], joint["range_min"], joint["range_max"])
                for name, joint in json.loads(file.read_text()).items()}
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"{file} cannot be read as a calibration file") from error
