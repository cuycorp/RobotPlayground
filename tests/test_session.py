"""rp teleop and rp calibrate, tested as a user types them. The arms are made up; `bench` comes from test_doctor."""
import os
from types import SimpleNamespace

import pytest
from test_devices import FOLLOWER, LEADER, path_of
from test_doctor import FILES, FOLLOWER_RULER, LEADER_RULER, NAMES, bench, line  # noqa: F401  (bench is a fixture)

from rp import cli, profile, registry, session

LIMIT = "    max_step_degrees: 10\ncameras:"


class FakeBus:
    """The port and the motors of one arm. Opening it changes no torque."""

    def __init__(self, role, log):
        self.role, self.log = role, log
        self.is_connected, self.goal = False, {}

    def connect(self):
        self.is_connected = True
        self.log.append(f"{self.role} port open")

    def disconnect(self, disable_torque=True):
        self.is_connected = False
        self.log.append(f"{self.role} released" if disable_torque else f"{self.role} port closed")

    def sync_read(self, register, normalize=True, num_retry=0):
        assert register == "Present_Position"
        if normalize:
            return {name: 5.0 for name in NAMES}
        return {name: 2000 + i for i, name in enumerate(NAMES)}

    def write(self, register, motor, value, normalize, num_retry):
        assert (register, normalize) == ("Goal_Position", False)
        self.goal[motor] = value
        self.log.append(f"{self.role} goal")


class FakeArm:
    """What session.py uses of a LeRobot arm. It writes down what happens."""

    def __init__(self, role, log, position):
        self.role, self.log, self.position, self.bus = role, log, position, FakeBus(role, log)
        self.calibration = {name: SimpleNamespace(range_min=0, range_max=4095) for name in NAMES}
        self.config = SimpleNamespace(num_read_retries=2)
        self.sent, self.breaks = [], None

    @property
    def is_connected(self):
        return self.bus.is_connected

    def connect(self, calibrate=True):
        assert calibrate is False, "LeRobot would offer to overwrite the calibration"
        self.bus.is_connected = True
        self.log.append(f"{self.role} connected")  # for a follower, the torque is on from here

    def disconnect(self):
        self.bus.disconnect()

    def get_action(self):
        if self.breaks:
            raise self.breaks
        return dict(self.position)

    def send_action(self, action):
        self.sent.append(action)
        return {joint: min(value, 10.0) for joint, value in action.items()}  # LeRobot limits one step


@pytest.fixture
def arms(bench, monkeypatch):
    bench.file.write_text(bench.file.read_text().replace("cameras:", LIMIT, 1))
    log = []
    position = {f"{name}.pos": 5.0 for name in NAMES}
    leader, follower = FakeArm("leader", log, position), FakeArm("follower", log, position)
    monkeypatch.setattr(session, "build", lambda robot, located, files: (leader, follower))
    bench.leader, bench.follower, bench.log = leader, follower, log
    return bench


def teleop(bench, seconds="0.1"):
    return bench.run("--seconds", seconds, command="teleop")


# Before the first movement

def test_nothing_moves_while_one_arm_holds_the_other_ruler(arms):
    arms.held[FOLLOWER] = LEADER_RULER
    result = teleop(arms)
    assert result.exit_code == 1
    assert "✘ Belongs to the other arm" in result.output and "Not started" in result.output
    assert arms.log == []


def test_nothing_moves_while_a_calibration_is_missing(arms):
    (arms.rulers / FILES[LEADER]).unlink()
    result = teleop(arms)
    assert result.exit_code == 1 and "make calibrate ROLE=leader" in result.output
    assert arms.log == []


def test_nothing_moves_without_a_step_limit(arms):
    arms.file.write_text(arms.file.read_text().replace("max_step_degrees: 10", "max_step_degrees: null"))
    result = teleop(arms)
    assert result.exit_code == 1 and "max_step_degrees" in result.output
    assert arms.log == []


# Following

def test_the_follower_gets_the_pose_of_the_leader(arms):
    result = teleop(arms)
    assert result.exit_code == 0, result.output
    assert arms.follower.sent and all(sent == arms.leader.position for sent in arms.follower.sent)


def test_the_follower_holds_its_own_pose_before_the_torque_comes_on(arms):
    teleop(arms)
    assert arms.follower.bus.goal == {name: 2000 + i for i, name in enumerate(NAMES)}
    last_goal = max(i for i, event in enumerate(arms.log) if event == "follower goal")
    assert last_goal < arms.log.index("follower connected")


def test_limited_steps_are_counted(arms):
    assert ", 0 of them limited" in teleop(arms).output
    arms.leader.position = {f"{name}.pos": 50.0 for name in NAMES}
    text = teleop(arms).output
    assert "limited" in text and ", 0 of them limited" not in text


@pytest.mark.parametrize("problem, exit_code, word", [
    (KeyboardInterrupt(), 0, "Stopped"),
    (ConnectionError("no answer from motor 3"), 1, "Connection lost"),
])
def test_both_arms_are_released_however_it_ends(arms, problem, exit_code, word):
    arms.leader.breaks = problem
    result = teleop(arms, "30")
    assert result.exit_code == exit_code and word in result.output
    assert arms.log[-2:] == ["follower released", "leader released"]


def test_the_leader_is_released_even_if_the_follower_does_not_answer(arms):
    def broken():
        raise ConnectionError("cable pulled")
    arms.follower.disconnect = broken
    result = teleop(arms)
    assert result.exit_code == 1 and "power" in result.output
    assert arms.log[-1] == "leader released"


def test_lerobot_gets_the_ports_the_files_and_the_step_limit(bench):
    bench.file.write_text(bench.file.read_text().replace("cameras:", LIMIT, 1))
    robot = profile.load(bench.file.parent, "so100-fc")
    leader, follower = session.build(robot, registry.locate(robot, bench.plugged), cli.calibration.files(robot))
    assert (leader.config.port, follower.config.port) == (path_of(LEADER), path_of(FOLLOWER))
    # LeRobot stops with a TypeError if this is a whole number instead of a float.
    assert follower.config.max_relative_target == 10 and isinstance(follower.config.max_relative_target, float)
    for arm, ruler in ((leader, LEADER_RULER), (follower, FOLLOWER_RULER)):
        assert {n: (c.homing_offset, c.range_min, c.range_max) for n, c in arm.calibration.items()} == ruler


# Calibration

@pytest.fixture
def new_ruler(arms, monkeypatch):
    def calibrate(arm, file):
        def record():
            assert arm.calibration == {}, "LeRobot would offer the old file"
            file.write_text("new")
        return record

    for role, arm, serial in (("leader", arms.leader, LEADER), ("follower", arms.follower, FOLLOWER)):
        arm.calibrate = calibrate(arm, arms.rulers / FILES[serial])
    monkeypatch.setattr(session, "build_one", lambda robot, located, files: getattr(arms, located.role))
    return arms


def test_calibrate_records_a_new_file_and_keeps_the_old_one(new_ruler):
    file = new_ruler.rulers / FILES[FOLLOWER]
    old = file.read_text()
    result = new_ruler.run("follower", command="calibrate")
    assert result.exit_code == 0, result.output
    assert file.read_text() == "new"
    assert [copy.read_text() for copy in file.parent.glob("so100-fc.json.*.old")] == [old]
    assert new_ruler.log == ["follower port open", "follower released"]


def test_calibrating_twice_keeps_both_old_files(new_ruler):
    file = new_ruler.rulers / FILES[FOLLOWER]
    os.utime(file, (0, 0))  # recorded long ago
    first = file.read_text()
    for _ in range(2):
        new_ruler.run("follower", command="calibrate")
    assert {copy.read_text() for copy in file.parent.glob("*.old")} == {first, "new"}


def test_calibrate_needs_motors_that_answer(new_ruler):
    new_ruler.silent[FOLLOWER] = {4, 5, 6}
    result = new_ruler.run("follower", command="calibrate")
    assert result.exit_code == 1 and "✘ Motor missing" in line(result.output, "Motors and power")
    assert new_ruler.log == []


def test_a_calibration_that_was_stopped_is_not_called_saved(new_ruler):
    def stopped():
        raise KeyboardInterrupt
    new_ruler.leader.calibrate = stopped
    result = new_ruler.run("leader", command="calibrate")
    assert result.exit_code == 1 and "Not finished" in result.output and "Saved" not in result.output
    assert new_ruler.log[-1] == "leader released"
