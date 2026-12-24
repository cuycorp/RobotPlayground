"""Session module: moves the arms with LeRobot. Callers run the doctor's checks first."""
from __future__ import annotations

import logging
import shutil
import signal
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from rp import cameras, checks
from rp.live import STOP, Live
from rp.profile import Profile, Role
from rp.registry import LocatedArm

if TYPE_CHECKING:
    from lerobot.robots.so_follower import SOFollower
    from lerobot.teleoperators.so_leader import SOLeader

STEPS_PER_SECOND = 60  # LeRobot's own default for teleoperation
LOOK_EVERY = 6  # steps of a teleoperation between two looks for the screens
GENTLE = 30  # degrees per second on the way to the first pose of a replay
SLOWEST_START = 2.0  # seconds; at least this long on that way
# Everyday names, in the order of the motors.
JOINTS = {"shoulder_pan": "Base turn", "shoulder_lift": "Shoulder", "elbow_flex": "Elbow", "wrist_flex": "Wrist bend",
          "wrist_roll": "Wrist turn", "gripper": "Gripper"}


@dataclass(frozen=True)
class Report:
    steps: int
    seconds: float
    limited: int  # steps in which the step limit held a joint back


@dataclass(frozen=True)
class Demonstration:
    fps: int
    wanted: list[dict[str, float]]  # the pose of the leader at every step: this is what the policy learns to send
    real: list[dict[str, float]]    # where the follower was at that step


@dataclass(frozen=True)
class Replayed:
    steps: int
    of: int
    worst: dict[str, float]  # per joint: the largest distance to where the follower was in the recording


def demonstration(repo: str, root: Path, number: int) -> Demonstration:
    """One episode from the disk. The first one is number 1."""
    from lerobot.datasets import LeRobotDataset

    dataset = LeRobotDataset(repo, root=root, episodes=[number - 1])
    names = dataset.features["action"]["names"]
    rows = dataset.select_columns(["action", "observation.state"])
    wanted, real = ([dict(zip(names, map(float, row[column]))) for row in rows] for column in ("action", "observation.state"))
    return Demonstration(dataset.fps, wanted, real)


def build(robot: Profile, arms: dict[Role, LocatedArm], files: dict[Role, Path], with_cameras: bool = False) -> tuple[SOLeader, SOFollower]:
    return build_one(robot, arms[Role.leader], files), build_one(robot, arms[Role.follower], files, with_cameras)


def build_one(robot: Profile, arm: LocatedArm, files: dict[Role, Path], with_cameras: bool = False) -> SOLeader | SOFollower:
    """LeRobot's object for one arm. It does not open the port yet. For LeRobot, the cameras are a part of the follower."""
    file = files[arm.role]
    common = {"port": arm.adapter.port, "id": file.stem, "calibration_dir": file.parent}
    if arm.role is Role.leader:
        from lerobot.teleoperators.so_leader import SO100Leader, SO100LeaderConfig  # slow to import

        return SO100Leader(SO100LeaderConfig(**common))
    from lerobot.robots.so_follower import SO100Follower, SO100FollowerConfig

    # LeRobot writes a long warning for every limited step, 60 times per second. We count them instead.
    logging.getLogger("lerobot.robots.utils").setLevel(logging.ERROR)
    seen = {name: cameras.config(camera) for name, camera in robot.cameras.items() if camera} if with_cameras else {}
    return SO100Follower(SO100FollowerConfig(**common, max_relative_target=robot.arms.follower.max_step_degrees, cameras=seen))


def teleoperate(leader: SOLeader, follower: SOFollower, seconds: float, live: Live) -> Report:
    """The follower copies the leader until the time is over or the user stops it. Then both arms go limp."""
    with released_at_the_end(follower, leader):
        # calibrate=False: LeRobot never asks "Press ENTER to use provided calibration file".
        leader.connect(calibrate=False)
        aim_at_own_pose(follower)
        follower.connect(calibrate=False)  # the torque comes on here
        live.tell(phase="moving", limit=seconds)
        return _follow(leader, follower, seconds, live)


def replay(follower: SOFollower, episode: Demonstration, live: Live) -> Replayed:
    """The follower repeats the recorded movement alone. It moves slowly to the first pose. Then it goes limp."""
    from lerobot.utils.cycle_timer import CycleTimer

    timer = CycleTimer(episode.fps, records_data=False, report=lambda _: None)
    apart: list[dict[str, float]] = []
    with released_at_the_end(follower.bus):
        try:
            aim_at_own_pose(follower)
            follower.connect(calibrate=False)  # the torque comes on here
            start, first = _pose(follower), episode.wanted[0]
            seconds = max(SLOWEST_START, max(abs(first[joint] - start[joint]) for joint in first) / GENTLE)
            live.tell(phase="ready", limit=round(seconds, 1))
            for step in range(1, round(seconds * episode.fps) + 1):
                timer.tick()
                follower.send_action(between(start, first, step / (seconds * episode.fps)))
                if live.pressed() == STOP:
                    return Replayed(0, len(episode.wanted), {})
                live.tell(joints=joints(follower, first, _pose(follower)))
                timer.wait()
            live.tell(phase="replaying", limit=round(len(episode.wanted) / episode.fps, 1))
            for wanted, real in zip(episode.wanted, episode.real):
                timer.tick()
                now = _pose(follower)
                follower.send_action(wanted)
                apart.append({joint: abs(now[joint] - real[joint]) for joint in real})
                live.tell(joints=joints(follower, wanted, now))
                if live.pressed() == STOP:
                    break
                timer.wait()
        except KeyboardInterrupt:
            pass  # the normal way to stop early
    worst = {joint: max(step[joint] for step in apart) for joint in apart[0]} if apart else {}
    return Replayed(len(apart), len(episode.wanted), worst)


def between(start: dict[str, float], goal: dict[str, float], part: float) -> dict[str, float]:
    """A pose on the way from start (0) to goal (1)."""
    part = min(1.0, part)
    return {joint: start[joint] + part * (goal[joint] - start[joint]) for joint in goal}


def joints(follower: SOFollower, wanted: dict[str, float], real: dict[str, float]) -> list[dict]:
    """Every joint, 0 to 100% of the follower's range. One ruler for both arms, so a gap is a real gap."""
    rows = []
    for number, (motor, name) in enumerate(JOINTS.items(), 1):
        ruler, key = follower.calibration[motor], f"{motor}.pos"
        half = (ruler.range_max - ruler.range_min) / 2 * 360 / 4095  # degrees; LeRobot puts 0 in the middle
        leads, follows = (value if motor == "gripper" else 50 + 50 * value / half for value in (float(wanted[key]), float(real[key])))
        rows.append({"motor": motor, "number": number, "name": name, "leader": round(leads, 1), "follower": round(follows, 1),
                     "check": asdict(checks.joint(name, abs(leads - follows)))})
    return rows


def _pose(follower: SOFollower) -> dict[str, float]:
    """Without the cameras."""
    positions = follower.bus.sync_read("Present_Position", num_retry=follower.config.num_read_retries)
    return {f"{motor}.pos": value for motor, value in positions.items()}


def calibrate(arm: SOLeader | SOFollower, file: Path) -> None:
    """LeRobot asks the user to move each joint, then writes the numbers to the motors and to the file."""
    if file.exists():
        recorded = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(file.stat().st_mtime))
        shutil.copy2(file, file.with_name(f"{file.name}.{recorded}.old"))  # a dataset may still depend on it
    arm.calibration = {}  # otherwise LeRobot offers the old file instead of a new calibration
    with released_at_the_end(arm.bus):
        arm.bus.connect()  # not arm.connect(): that switches on the torque of the follower
        arm.calibrate()


def _follow(leader: SOLeader, follower: SOFollower, seconds: float, live: Live) -> Report:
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
            if steps % LOOK_EVERY == 1:
                live.tell(joints=joints(follower, wanted, _pose(follower)))
                if live.pressed() == STOP:
                    break
            timer.wait()
    except KeyboardInterrupt:
        pass  # the normal way to stop early
    return Report(steps, time.perf_counter() - start, limited)


def aim_at_own_pose(follower: SOFollower) -> None:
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
def released_at_the_end(*devices) -> Iterator[None]:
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


@contextmanager
def not_cut_off() -> Iterator[None]:
    """A Ctrl-C in the middle of saving would damage the dataset, so it waits until the end of the block."""
    asked = []
    before = {s: signal.signal(s, lambda number, _: asked.append(number)) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for s, handler in before.items():
            signal.signal(s, handler)
    if asked:
        raise KeyboardInterrupt


def _release(devices: list) -> None:
    """All of them, even if one does not answer."""
    if not devices:
        return
    try:
        if devices[0].is_connected:
            devices[0].disconnect()
    finally:
        _release(devices[1:])
