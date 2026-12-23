"""The cameras, tested as a user types the command and through the web addresses. Only the phone is made up: its cable, its driver and its pictures."""
import errno
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from test_doctor import bench  # noqa: F401  (bench is a fixture)

from rp import cameras, history, reservation, watch, web
from rp.reservation import reserve

EXTERIOR = "  exterior: { source: phone, device: /dev/video20, width: 640, height: 480, fps: 30 }\n"


class Phone:
    """What LeRobot's OpenCVCamera gives. Its errors are copied from LeRobot 0.7.0. Time is made up, so tests are quick and exact."""

    def __init__(self):
        self.now = 0.0
        self.fps = 30
        self.brightness = 120
        self.size = (640, 480)
        self.frozen = False
        self.device_error = None
        self.sending = True  # is a program putting pictures into the virtual camera?
        self.reader = None   # the driver allows only one
        self.pauses = {}     # picture number -> extra seconds before it
        self.count = 0

    def connect(self, camera):
        assert self.sending, "the real driver waits here forever"
        if self.reader:
            raise ConnectionError(f"Failed to open OpenCVCamera({camera.device}).")
        if self.size != (camera.width, camera.height):
            raise RuntimeError(f"failed to set capture_width={camera.width} (actual_width={self.size[0]}, width_success=True).")
        self.reader = self
        return self

    def not_ready(self, device):
        return cameras.Reason.busy if self.reader else None if self.sending else cameras.Reason.silent

    def async_read(self, timeout_ms):
        time.sleep(0.001)
        if not self.sending:
            self.now += timeout_ms / 1000
            raise TimeoutError(f"Timed out waiting for frame after {timeout_ms} ms.")
        self.count += 1
        self.now += 1 / self.fps + self.pauses.get(self.count, 0)
        noise = 0 if self.frozen else self.count % 2  # a real camera never gives the same picture twice
        return np.full((480, 640, 3), self.brightness + noise, np.uint8)

    def disconnect(self):
        self.reader = None


@pytest.fixture
def phone(bench, monkeypatch):
    phone = Phone()
    bench.file.write_text(bench.file.read_text().replace("cameras:\n", "cameras:\n" + EXTERIOR))
    monkeypatch.setenv("RP_PHONE", "device")
    monkeypatch.setattr(cameras, "clock", lambda: phone.now)
    monkeypatch.setattr(cameras, "connect", phone.connect)
    monkeypatch.setattr(cameras, "open_error", lambda device: phone.device_error)
    monkeypatch.setattr(cameras, "not_ready", phone.not_ready)
    return phone


def check(bench, name="exterior"):
    return bench.run("--camera", name)


def test_a_steady_picture_passes_every_check_with_its_evidence(bench, phone):
    result = check(bench)
    assert result.exit_code == 0 and result.output.count("✔") == 4
    for evidence in ("/dev/video20", "640 x 480", "30.0 pictures per second"):
        assert evidence in result.output
    assert phone.reader is None  # closed again


@pytest.mark.parametrize("adb, word, step", [
    ("unauthorized", "✋ Allow on phone", "accept"),
    ("missing", "✘ Not connected", "USB debugging"),
    ("several", "✋ Choose one phone", "ANDROID_SERIAL"),
    ("no permissions", "✘ Not allowed", "apt install"),
    ("offline", "✘ Does not answer", "cable"),
])
def test_the_phone_comes_first(bench, phone, monkeypatch, adb, word, step):
    monkeypatch.setenv("RP_PHONE", adb)
    output = check(bench).output
    assert word in output and step in output and output.count("○ Waiting") == 3


def test_without_a_look_at_the_phone_the_picture_is_still_checked(bench, phone, monkeypatch):
    monkeypatch.delenv("RP_PHONE")
    output = check(bench).output
    assert output.count("✔") == 3 and "Phone" not in output


def test_no_virtual_camera(bench, phone):
    phone.device_error = errno.ENOENT
    result = check(bench)
    assert result.exit_code == 1 and "✘ Missing" in result.output and "make camera" in result.output


def test_docker_does_not_allow_the_camera(bench, phone):
    phone.device_error = errno.EPERM
    assert "✘ Not allowed" in (output := check(bench).output) and "device_cgroup_rules" in output


def test_droidcam_is_not_started(bench, phone):
    phone.sending = False
    result = check(bench)
    assert result.exit_code == 1 and "✘ No picture" in result.output and "DroidCam" in result.output


def test_another_program_reads_the_camera(bench, phone):
    phone.reader = "a browser"
    assert "✘ In use" in check(bench).output


def test_another_size_than_the_profile(bench, phone):
    phone.size = (1280, 720)
    assert "✘ Other settings" in (output := check(bench).output) and "actual_width=1280" in output


def test_a_black_picture(bench, phone):
    phone.brightness = 2
    assert "✋ Black picture" in (output := check(bench).output) and "awake" in output


def test_a_frozen_picture(bench, phone):
    phone.frozen = True
    assert "✋ Frozen picture" in (output := check(bench).output) and "never changes" in output


def test_a_typo_in_the_source_is_an_error(bench, phone):
    bench.file.write_text(bench.file.read_text().replace("source: phone", "source: Phone"))
    assert (result := check(bench)).exit_code == 1 and "cameras.exterior.source" in result.output


def test_a_slow_picture(bench, phone):
    phone.fps = 15
    assert "✋ Not steady" in (output := check(bench).output) and "15.0 pictures per second" in output


def test_a_picture_that_stops_for_a_moment(bench, phone):
    phone.pauses[40] = 0.5
    assert "✋ Not steady" in (output := check(bench).output) and "533 ms" in output


def test_an_empty_place_is_no_failure(bench, phone):
    result = check(bench, "wrist")
    assert result.exit_code == 0 and "○ Not installed" in result.output


def test_an_unknown_camera_is_refused_with_the_names(bench, phone):
    result = check(bench, "wrst")
    assert result.exit_code != 0 and "exterior" in result.output and "wrist" in result.output


def test_the_doctor_checks_arms_and_cameras_and_keeps_both(bench, phone, tmp_path):
    output = bench.run().output
    assert "Leader" in output and "Exterior camera" in output and "Wrist" not in output
    assert [e.part for e in history.latest(tmp_path / "state", 5)] == ["exterior", "follower", "leader"]
    assert "Exterior camera" not in bench.run("--arm", "leader").output


def test_two_cameras_must_have_the_same_size(bench, phone):
    bench.file.write_text(bench.file.read_text().replace("wrist: null", "wrist: { source: usb, device: /dev/video2, width: 320, height: 240, fps: 30 }"))
    result = check(bench)
    assert result.exit_code == 1 and "same size" in result.output


def test_another_rp_command_reads_the_camera(bench, phone, tmp_path, monkeypatch):
    monkeypatch.setattr(reservation, "WAIT", 0)
    with reserve(tmp_path / "state", reservation.camera("exterior")):
        output = check(bench).output
    assert "✘ In use" in output and "rp command" in output and phone.count == 0


# The app: a live picture, read only while somebody looks

@pytest.fixture
def screen(bench, phone, tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "phone").write_text("device\n")
    return TestClient(web.create_app(tmp_path), base_url="http://localhost:8000")


def seen(screen, word):
    """The exterior camera, once it shows this word."""
    for _ in range(600):
        exterior, wrist = screen.get("/api/devices").json()["cameras"]
        if exterior["state"]["word"] == word:
            return exterior
        time.sleep(0.01)
    raise AssertionError(f"never '{word}', but {exterior['state']}")


def test_the_app_shows_the_live_picture(screen, phone):
    exterior = seen(screen, "Live")
    assert exterior["has_picture"]
    assert exterior["name"] == "exterior" and exterior["state"]["value"] == "640 x 480 · 30 per second"
    picture = screen.get("/api/cameras/exterior/picture")
    assert picture.headers["content-type"] == "image/jpeg" and picture.content[:2] == b"\xff\xd8"
    assert picture.headers["cross-origin-resource-policy"] == "same-origin" and picture.headers["cache-control"] == "no-store"


def test_an_empty_place_stays_grey_in_the_app(screen):
    wrist = screen.get("/api/devices").json()["cameras"][1]
    assert (wrist["state"]["colour"], wrist["state"]["word"], wrist["state"]["next_step"]) == ("grey", "Not installed", "")
    assert screen.get("/api/cameras/wrist/picture").status_code == 404
    assert screen.get("/api/cameras/nothing/picture").status_code == 404


def test_an_unplugged_phone_turns_red_and_comes_back(screen, phone, tmp_path):
    seen(screen, "Live")
    phone.sending = False
    assert seen(screen, "No picture")["state"]["colour"] == "red"
    assert screen.get("/api/cameras/exterior/picture").status_code == 404  # no old picture
    (tmp_path / "state" / "phone").write_text("missing\n")
    assert "USB debugging" in seen(screen, "Not connected")["state"]["next_step"]
    assert not seen(screen, "Not connected")["has_picture"]
    (tmp_path / "state" / "phone").write_text("device\n")
    phone.sending = True
    seen(screen, "Live")


def test_a_fresh_app_without_a_picture_offers_to_connect(screen, phone, tmp_path):
    (tmp_path / "state" / "camera_connection").write_text("idle\n")
    phone.sending = False
    assert seen(screen, "No picture")["can_connect"]


def test_the_app_lets_go_of_the_camera_for_a_command(screen, bench, phone):
    seen(screen, "Live")
    assert "✔ Steady" in check(bench).output
    seen(screen, "Live")


def test_the_app_lets_go_when_nobody_looks(screen, phone, monkeypatch):
    monkeypatch.setattr(watch, "NOBODY_LOOKS", 0.05)
    seen(screen, "Live")
    for _ in range(300):
        if phone.reader is None:
            return
        time.sleep(0.01)
    raise AssertionError("the camera stays open")


def test_the_history_shows_a_camera_check(screen, bench, phone):
    check(bench)
    entry = screen.get("/api/history").json()[0]
    assert entry["part"] == "exterior" and entry["command"] == "make doctor CAMERA=exterior" and "Exterior camera" in entry["text"]


# The button Connect: the app asks, and scripts/watch_ports.sh on the laptop does it

CONNECT = "/api/cameras/exterior/connect"


def test_connect_asks_the_laptop_and_shows_how_it_went(screen, phone, tmp_path):
    state = tmp_path / "state"
    (state / "camera_connection").write_text("idle\n")
    phone.sending = False
    assert seen(screen, "No picture")["can_connect"]
    assert screen.post(CONNECT).status_code == 202 and (state / "camera_request").exists()
    assert seen(screen, "Connecting")["state"]["colour"] == "grey"
    (state / "camera_connection").write_text("failed Video: Connect failed to the phone\n")
    failed = seen(screen, "Does not connect")
    assert "Connect failed" in failed["state"]["evidence"] and failed["can_connect"]
    (state / "camera_connection").write_text("driver\n")
    assert "make camera-driver" in seen(screen, "Start the driver")["state"]["next_step"]
    (state / "camera_connection").write_text("connected\n")
    phone.sending = True
    assert not seen(screen, "Live")["can_connect"]


def test_connect_is_refused_if_the_laptop_does_not_listen(screen, phone, tmp_path):
    phone.sending = False
    assert not seen(screen, "No picture")["can_connect"]
    assert screen.post(CONNECT).status_code == 409 and not (tmp_path / "state" / "camera_request").exists()


def test_only_an_installed_camera_of_this_page_can_be_connected(screen, tmp_path):
    (tmp_path / "state" / "camera_connection").write_text("idle\n")
    assert screen.post("/api/cameras/wrist/connect").status_code == 409
    assert screen.post("/api/cameras/nothing/connect").status_code == 404
    assert screen.post(CONNECT, headers={"Origin": "https://example.com"}).status_code == 403
