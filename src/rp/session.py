"""Session module: moves the arms with LeRobot. Callers run the doctor's checks first."""
from __future__ import annotations

import logging
import shutil
import signal
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from rp.profile import Profile, Role
from rp.registry import LocatedArm

if TYPE_CHECKING:
    from lerobot.robots.so_follower import SOFollower
    from lerobot.teleoperators.so_leader import SOLeader

STEPS_PER_SECOND = 60  # LeRobot's own default for teleoperation


@dataclass(frozen=True)
class Report:
    steps: int
    seconds: float
    limited: int  # steps in which the step limit held a joint back


def build(robot: Profile, arms: dict[Role, LocatedArm], files: dict[Role, Path]) -> tuple[SOLeader, SOFollower]:
    return build_one(robot, arms[Role.leader], files), build_one(robot, arms[Role.follower], files)


def build_one(robot: Profile, arm: LocatedArm, files: dict[Role, Path]) -> SOLeader | SOFollower:
    """LeRobot's object for one arm. It does not open the port yet."""
    file = files[arm.role]
    common = {"port": arm.adapter.port, "id": file.stem, "calibration_dir": file.parent}
    if arm.role is Role.leader:
        from lerobot.teleoperators.so_leader import SO100Leader, SO100LeaderConfig  # slow to import

        return SO100Leader(SO100LeaderConfig(**common))
    from lerobot.robots.so_follower import SO100Follower, SO100FollowerConfig

    # LeRobot writes a long warning for every limited step, 60 times per second. We count them instead.
    logging.getLogger("lerobot.robots.utils").setLevel(logging.ERROR)
    return SO100Follower(SO100FollowerConfig(**common, max_relative_target=robot.arms.follower.max_step_degrees))


def teleoperate(leader: SOLeader, follower: SOFollower, seconds: float) -> Report:
    """The follower copies the leader until the time is over or the user stops it. Then both arms go limp."""
    with _released_at_the_end(follower, leader):
        # calibrate=False: LeRobot never asks "Press ENTER to use provided calibration file".
        leader.connect(calibrate=False)
        _aim_at_own_pose(follower)
        follower.connect(calibrate=False)  # the torque comes on here
        return _follow(leader, follower, seconds)


def calibrate(arm: SOLeader | SOFollower, file: Path) -> None:
    """LeRobot asks the user to move each joint, then writes the numbers to the motors and to the file."""
    if file.exists():
        recorded = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(file.stat().st_mtime))
        shutil.copy2(file, file.with_name(f"{file.name}.{recorded}.old"))  # a dataset may still depend on it
    arm.calibration = {}  # otherwise LeRobot offers the old file instead of a new calibration
    with _released_at_the_end(arm.bus):
        arm.bus.connect()  # not arm.connect(): that switches on the torque of the follower
        arm.calibrate()


def _follow(leader: SOLeader, follower: SOFollower, seconds: float) -> Report:
    from lerobot.utils.cycle_timer import CycleTimer

    timer = CycleTimer(STEPS_PER_SECOND, records_data=False)
    steps = limited = 0
    start = time.perf_counter()
    try:
        while time.perf_counter() - start < seconds:
            timer.tick()
            wanted = leader.get_action()
            sent = follower.send_action(wanted)
            steps += 1
            limited += any(abs(sent[joint] - wanted[joint]) > 0.001 for joint in wanted)
            timer.wait()
    except KeyboardInterrupt:
        pass  # the normal way to stop early
    return Report(steps, time.perf_counter() - start, limited)


def _aim_at_own_pose(follower: SOFollower) -> None:
    """Make "stay where you are" the goal while the torque is off.

    connect() switches the torque on before any goal is sent, and the step limit only works on goals we send.
    An old goal in the motors could therefore make the arm jump.
    """
    follower.bus.connect()
    try:
        here = follower.bus.sync_read("Present_Position", normalize=False, num_retry=2)
        for motor, position in here.items():
            follower.bus.write("Goal_Position", motor, position, normalize=False, num_retry=2)
    finally:
        follower.bus.disconnect(disable_torque=False)  # this function only sets the goal


@contextmanager
def _released_at_the_end(*devices) -> Iterator[None]:
    """Switch the torque off and close the ports, however the session ends."""
    def stop(*_) -> None:
        raise KeyboardInterrupt

    before = {s: signal.signal(s, stop) for s in (signal.SIGTERM, signal.SIGHUP)}  # docker stop, closed terminal
    before[signal.SIGINT] = signal.getsignal(signal.SIGINT)
    try:
        yield
    finally:
        for s in before:
            signal.signal(s, signal.SIG_IGN)  # a second Ctrl-C must not leave the torque on
        try:
            _release(list(devices))
        finally:
            for s, handler in before.items():
                signal.signal(s, handler)


def _release(devices: list) -> None:
    """All of them, even if one does not answer."""
    if not devices:
        return
    try:
        if devices[0].is_connected:
            devices[0].disconnect()
    finally:
        _release(devices[1:])
