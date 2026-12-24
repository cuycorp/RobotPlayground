"""rp record and rp replay, tested as a user types them, with LeRobot's own arms and a real dataset on disk.
Only the motors, the phone and the time to get ready are made up."""
import json
import os
import shutil
import signal
import threading
import time
from contextlib import nullcontext
from types import SimpleNamespace

import numpy as np
import pytest
from test_cameras import phone  # noqa: F401  (phone is a fixture)
from test_devices import FOLLOWER, LEADER
from test_doctor import FOLLOWER_RULER, NAMES, bench  # noqa: F401  (bench is a fixture)
from test_session import LIMIT

from rp import checks, live, recording, session

DATASET = "someone/cube"  # from the profile in test_devices


class Motors:
    """What LeRobot's arms use of a motor bus, in degrees. The follower is where it was sent."""

    def __init__(self, role, log):
        self.role, self.log = role, log
        self.is_connected = False
        self.is_calibrated = True
        self.motors = dict.fromkeys(NAMES)
        self.at = {name: 0.0 for name in NAMES}
        self.goals = []
        self.moves = None    # a function of time, for the hand on the leader
        self.breaks = None   # (after how many looks, error)

    def connect(self):
        self.is_connected = True

    def disconnect(self, disable_torque=True):
        self.is_connected = False
        if disable_torque or self.role == "leader":  # the torque of the leader is never on
            self.log.append(f"{self.role} released")

    def sync_read(self, register, normalize=True, num_retry=0):
        if self.breaks:
            left, error = self.breaks
            if not left:
                raise error
            self.breaks = left - 1, error
        if self.moves:
            self.at = {name: self.moves(time.perf_counter()) for name in NAMES}
        return dict(self.at) if normalize else {name: 2000 for name in NAMES}

    def sync_write(self, register, goals):
        self.goals.append(goals)
        self.at = dict(goals)

    def torque_disabled(self):
        return nullcontext()

    def write(self, *_, **__):
        pass

    configure_motors = set_operating_mode = disable_torque = write


class Lens:
    """LeRobot's camera, as the follower uses it while recording."""
    width, height, fps, use_rgb = 640, 480, 30, True

    def __init__(self, log):
        self.log, self.is_connected, self.still, self.error = log, False, False, None
        self._picture = np.broadcast_to(np.linspace(0, 255, 640, dtype=np.uint8)[None, :, None], (480, 640, 3)).copy()

    def connect(self):
        self.is_connected = True

    def disconnect(self):
        self.is_connected = False
        self.log.append("camera closed")

    def read_latest(self):
        if self.error:
            self.is_connected = False
            raise self.error
        if not self.still:
            self._picture = self._picture.copy()
        return self._picture


@pytest.fixture
def studio(bench, phone, tmp_path, monkeypatch):
    bench.file.write_text(bench.file.read_text().replace("cameras:", LIMIT, 1))
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(recording, "folder", lambda dataset: tmp_path / "datasets" / dataset)
    monkeypatch.setattr(recording, "GLIDE", 0.1)
    monkeypatch.setattr(recording, "SETTLE", 0.1)
    monkeypatch.setattr(session, "SLOWEST_START", 0.1)
    monkeypatch.setattr(live, "EVERY", 0.02)
    log = []
    bench.log, bench.lens = log, Lens(log)
    bench.motors = {"leader": Motors("leader", log), "follower": Motors("follower", log)}
    original = session.build_one

    def build_one(robot, arm, files, with_cameras=False):
        made = original(robot, arm, files, with_cameras)
        made.bus = bench.motors[arm.role]
        if with_cameras:
            assert list(made.cameras) == ["exterior"]
            made.cameras = {"exterior": bench.lens}
        return made

    monkeypatch.setattr(session, "build_one", build_one)
    bench.root, bench.state = tmp_path / "datasets" / DATASET, tmp_path / "state"
    return bench


def record(studio, episodes=1, seconds=0.3, *more):
    return studio.run("--episodes", str(episodes), "--seconds", str(seconds), "--ready", "0", *more, command="record")


def press(studio, *steps):
    """Press buttons while the command runs: (phase, button) one after the other."""
    def hand():
        for phase, button in steps:
            deadline = time.monotonic() + 60
            while (live.running(studio.state) or {}).get("phase") != phase and time.monotonic() < deadline:
                time.sleep(0.01)
            live.press(studio.state, button)
            time.sleep(0.15)
    threading.Thread(target=hand, daemon=True).start()


def rows(studio, number=1):
    return session.demonstration(DATASET, studio.root, number)


# Before the first movement

@pytest.mark.parametrize("broken, word", [
    (lambda s, p: s.held.update({FOLLOWER: s.held[LEADER]}), "Belongs to the other arm"),
    (lambda s, p: setattr(p, "brightness", 0), "Black picture"),
    (lambda s, p: setattr(p, "fps", 15), "Not steady"),
    (lambda s, p: s.file.write_text(s.file.read_text().replace("max_step_degrees: 10", "max_step_degrees: null")), "choose a step limit"),
])
def test_nothing_is_recorded_until_everything_is_green(studio, phone, broken, word):
    broken(studio, phone)
    result = record(studio)
    assert result.exit_code == 1 and word in result.output and "Not started" in result.output
    assert studio.log == [] and not studio.root.exists()
    assert live.read(studio.state)["result"]["colour"] != "green"  # the screen knows it too


def test_a_robot_without_a_camera_cannot_record(studio):
    lines = [row for row in studio.file.read_text().splitlines() if "exterior:" not in row]
    studio.file.write_text("\n".join(lines))
    result = record(studio)
    assert result.exit_code == 1 and "add a camera" in result.output and studio.log == []


# Recording

def test_every_demonstration_is_on_disk_with_the_pose_of_both_arms(studio):
    studio.motors["leader"].at = {name: 5.0 for name in NAMES}
    result = record(studio, episodes=2, seconds=1)
    assert result.exit_code == 0, result.output
    assert "✔ Finished" in result.output and "2 of 2 demonstrations saved" in result.output and result.output.count(" frames, ") == 2 and "Map" not in result.output, result.output
    assert recording.lengths(studio.root) == pytest.approx([1, 1], abs=0.07)
    movement = rows(studio, 2)
    assert movement.fps == 30 and movement.wanted[0] == {f"{name}.pos": 5.0 for name in NAMES}
    assert movement.real[-1] == {f"{name}.pos": 5.0 for name in NAMES}
    info = json.loads((studio.root / "meta" / "info.json").read_text())
    assert info["features"]["observation.images.exterior"]["shape"] == [480, 640, 3]


def test_a_second_session_adds_to_the_same_dataset(studio):
    record(studio)
    result = record(studio)
    assert "It has 1 demonstrations" in result.output, result.output
    assert len(recording.lengths(studio.root)) == 2


def test_the_follower_glides_to_the_leader_before_the_recording(studio):
    studio.motors["leader"].at = {name: 8.0 for name in NAMES}
    record(studio)
    first = [goals["elbow_flex"] for goals in studio.motors["follower"].goals][:4]
    assert first == sorted(first) and first[0] < 4
    assert rows(studio).real[0]["elbow_flex.pos"] == 8.0


def test_finish_ends_the_demonstration_early_and_saves_it(studio):
    press(studio, ("recording", live.FINISH))
    result = record(studio, seconds=20)
    assert "1 of 1 demonstrations saved" in result.output and recording.lengths(studio.root)[0] < 5


def test_redo_throws_the_demonstration_away_and_repeats_it(studio):
    press(studio, ("recording", live.REDO), ("recording", live.FINISH))
    result = record(studio, seconds=20)
    assert result.output.count("get ready") == 2 and "1 of 1 demonstrations saved" in result.output, result.output
    assert len(recording.lengths(studio.root)) == 1


def test_stop_keeps_what_was_saved_and_drops_the_rest(studio):
    press(studio, ("recording", live.FINISH), ("ready", live.START), ("recording", live.STOP))
    result = record(studio, 3, 20)
    assert result.exit_code == 0 and "✔ Stopped" in result.output and "1 of 3 demonstrations saved" in result.output
    assert len(recording.lengths(studio.root)) == 1


def test_stopping_before_the_first_demonstration_leaves_no_empty_dataset(studio):
    press(studio, ("ready", live.STOP))
    result = record(studio, 1, 20)
    assert "Nothing saved" in result.output and not studio.root.exists()


def test_a_button_of_an_earlier_session_does_nothing(studio):
    studio.state.mkdir(exist_ok=True)
    (studio.state / live.BUTTON).write_text("deadbeef stop\n")
    assert "1 of 1 demonstrations saved" in record(studio).output


@pytest.mark.parametrize("sign", [signal.SIGINT, signal.SIGTERM])
def test_ctrl_c_releases_the_arms_and_keeps_the_dataset_readable(studio, sign):
    def later():
        while len((live.running(studio.state) or {}).get("saved", [])) < 1:
            time.sleep(0.01)
        os.kill(os.getpid(), sign)
    threading.Thread(target=later, daemon=True).start()
    result = record(studio, 50)
    assert result.exit_code == 0, result.output
    assert studio.log == ["follower released", "camera closed", "leader released"]
    assert len(recording.lengths(studio.root)) >= 1 and rows(studio).wanted


def test_a_power_cut_loses_only_the_demonstration_in_progress(studio, tmp_path):
    """A copy of the files, taken while the second one is recorded, is what a power cut leaves on the disk."""
    copy = tmp_path / "after_the_power_cut"

    def cut():
        while not ((now := live.running(studio.state) or {}).get("phase") == "recording" and now["saved"]):
            time.sleep(0.01)
        shutil.copytree(studio.root, copy)
        live.press(studio.state, live.STOP)
    threading.Thread(target=cut, daemon=True).start()
    press(studio, ("recording", live.FINISH))
    record(studio, 2, 20)
    assert len(recording.lengths(copy)) == 1
    assert session.demonstration(DATASET, copy, 1).wanted


def test_a_full_disk_does_not_kill_the_stop_button(studio, monkeypatch):
    def full(self):
        raise OSError("No space left on device")
    original = live.Live._write

    def later():
        while (live.running(studio.state) or {}).get("phase") != "recording":
            time.sleep(0.01)
        monkeypatch.setattr(live.Live, "_write", full)
        time.sleep(0.2)
        monkeypatch.setattr(live.Live, "_write", original)
        live.press(studio.state, live.STOP)
    threading.Thread(target=later, daemon=True).start()
    start = time.monotonic()
    assert "Nothing saved" in record(studio, 1, 40).output and time.monotonic() - start < 38


def test_a_lost_camera_still_switches_the_torque_off(studio):
    def later():
        while (live.running(studio.state) or {}).get("phase") != "recording":
            time.sleep(0.01)
        studio.lens.error = TimeoutError("latest frame is too old: 512.0 ms")
    threading.Thread(target=later, daemon=True).start()
    result = record(studio, 1, 20)
    assert result.exit_code == 1 and "✘ Connection lost" in result.output and "too old" in result.output
    assert "follower released" in studio.log and "leader released" in studio.log


def test_pictures_that_stand_still_are_reported(studio):
    studio.lens.still = True
    result = record(studio, 1, 0.5)
    assert "✋ Look at it" in result.output and "Replay it" in result.output


@pytest.mark.parametrize("per_second, longest_wait, repeated, word", [
    (29.8, 0.07, 71, "Complete"),       # a phone with 25 pictures per second
    (27.0, 0.07, 5, "Look at it"), (30.0, 0.4, 12, "Look at it"),
    (30.0, 0.1, 278, "Look at it"),     # a phone that dropped to 10 per second: two of three frames are old
])
def test_a_demonstration_is_complete_only_without_gaps(per_second, longest_wait, repeated, word):
    assert checks.episode(recording.Episode(1, 14.0, 417, 30, per_second, repeated, longest_wait, 0)).word == word


def test_lost_pictures_are_never_saved_in_silence(studio, monkeypatch):
    monkeypatch.setattr(recording, "_lost", lambda dataset: 3)
    result = record(studio)
    assert result.exit_code == 1 and "Laptop too slow" in result.output and "3 pictures" in result.output and not studio.root.exists()


def test_a_dataset_with_other_settings_is_not_mixed(studio):
    record(studio)
    info = studio.root / "meta" / "info.json"
    info.write_text(info.read_text().replace('"robot_type": "so_follower"', '"robot_type": "koch_follower"'))
    studio.log.clear()
    result = record(studio)
    assert result.exit_code == 1 and "other settings" in result.output and studio.log == []


def test_one_dataset_teaches_one_task(studio):
    record(studio)
    studio.log.clear()
    result = studio.run("--task", "Stack the cups", command="record")
    assert result.exit_code == 1 and "Put the cube in the box" in result.output and studio.log == []
    assert len(recording.lengths(studio.root)) == 1


def test_a_dataset_that_was_cut_off_is_reported_and_not_touched(studio):
    record(studio)
    file = next((studio.root / "meta" / "episodes").rglob("*.parquet"))
    file.write_bytes(b"half a file")
    result = record(studio)
    assert result.exit_code == 1 and "damaged" in result.output and file.read_bytes() == b"half a file"


def test_a_full_disk_stops_before_the_arms_move(studio, monkeypatch):
    monkeypatch.setattr(checks.shutil, "disk_usage", lambda _: SimpleNamespace(free=1e9))
    result = record(studio)
    assert result.exit_code == 1 and "1 GB free" in result.output and studio.log == []


def test_the_screens_see_the_session_and_no_picture_stays(studio):
    seen = []

    def look():
        while not seen or seen[-1]["phase"] != "ended":
            now = live.read(studio.state)
            if now and now["phase"] == "recording" and live.picture(studio.state, "exterior"):
                now["picture"] = True
            seen.extend([now] if now else [])
            time.sleep(0.01)
    watcher = threading.Thread(target=look, daemon=True)
    watcher.start()
    record(studio, 1, 0.6)
    watcher.join(5)
    recordings = [now for now in seen if now["phase"] == "recording"]
    assert any(now.get("picture") for now in recordings)
    assert [joint["name"] for joint in recordings[-1]["joints"]][:3] == ["Base turn", "Shoulder", "Elbow"]
    assert seen[-1]["result"]["word"] == "Finished" and not list(studio.state.glob("*.jpg"))


# Replay

def test_the_follower_repeats_the_recorded_movement(studio):
    start = time.perf_counter()
    studio.motors["leader"].moves = lambda now: round(min(9.0, (now - start) * 2), 3)
    record(studio, 1, 0.5)
    movement = rows(studio)
    studio.motors["follower"].goals.clear()
    studio.motors["follower"].at = {name: 0.0 for name in NAMES}
    studio.log.clear()
    result = studio.run("1", "--yes", command="replay")
    assert result.exit_code == 0, result.output
    assert "✔ Finished" in result.output and "Largest distance" in result.output
    played = [goals["elbow_flex"] for goals in studio.motors["follower"].goals][-len(movement.wanted):]
    assert played == pytest.approx([step["elbow_flex.pos"] for step in movement.wanted])
    assert studio.log == ["follower released"]


def test_a_far_away_arm_goes_slowly_to_the_first_pose(studio):
    record(studio)
    studio.motors["follower"].goals.clear()
    studio.motors["follower"].at = {name: 60.0 for name in NAMES}
    studio.run("1", "--yes", command="replay")
    way = [60.0] + [goals["elbow_flex"] for goals in studio.motors["follower"].goals]
    assert max(abs(b - a) for a, b in zip(way, way[1:])) <= session.GENTLE / 30 + 0.01


def test_replay_asks_before_the_arm_moves(studio):
    record(studio)
    studio.log.clear()
    assert studio.run("1", command="replay").exit_code == 1 and studio.log == []


def test_replay_of_an_episode_that_does_not_exist(studio):
    assert "record first" in studio.run("1", "--yes", command="replay").output
    record(studio)
    result = studio.run("7", "--yes", command="replay")
    assert result.exit_code == 1 and "from 1 to 1" in result.output


def test_a_motor_that_stops_answering_during_a_replay(studio):
    record(studio)
    studio.motors["follower"].breaks = 6, ConnectionError("no answer from motor 3")
    studio.log.clear()
    result = studio.run("1", "--yes", command="replay")
    assert result.exit_code == 1 and "✘ Connection lost" in result.output and "motor 3" in result.output
    assert studio.log == ["follower released"]
