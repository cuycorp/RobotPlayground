"""The app, tested through its web addresses. The arms are made up; `bench` comes from test_doctor."""
import errno
import os
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from test_devices import FOLLOWER, LEADER, NEW, PHONE, adapter
from test_doctor import LEADER_RULER, bench  # noqa: F401  (bench is a fixture)

from rp import checks, reservation, web
from rp.reservation import reserve


class Browser:
    def __init__(self, folder):
        self.folder = folder
        self.http = TestClient(web.create_app(folder), base_url="http://localhost:8000")

    def devices(self):
        return self.http.get("/api/devices").json()

    def arm(self, role):
        """The arm after its check is finished."""
        for _ in range(500):
            arm = next(a for a in self.devices()["arms"] if a["role"] == role)
            if not arm["checking"]:
                return arm
            time.sleep(0.01)
        raise AssertionError("the check never ends")

    def check(self, role):
        assert self.http.post(f"/api/check/{role}").status_code == 202
        return self.arm(role)


@pytest.fixture
def browser(bench, tmp_path, monkeypatch):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "port_programs").write_text("")  # the laptop was searched just now: no program uses a port
    monkeypatch.setattr(checks, "hugging_face", lambda: checks.Check("Hugging Face", "green", "Connected", "user someone"))
    return Browser(tmp_path)


def test_both_arms_are_checked_by_themselves_and_ready(browser):
    for role in ("leader", "follower"):
        assert browser.arm(role)["state"]["word"] == "Ready"


# Unplugging and plugging in

def test_an_unplugged_arm_is_red_at_once_and_ready_again_after_the_replug(browser, bench):
    browser.arm("follower")
    bench.plugged, bench.usb = [adapter(LEADER)], [LEADER]
    now = {a["role"]: a for a in browser.devices()["arms"]}  # the very next look
    assert (now["follower"]["state"]["colour"], now["follower"]["state"]["word"]) == ("red", "Not found")
    assert now["leader"]["state"]["word"] == "Ready"
    assert browser.arm("follower")["last"]["result"]["name"] == "Cable and USB"

    bench.plugged, bench.usb = [adapter(LEADER), adapter(FOLLOWER, "/dev/ttyACM2")], [LEADER, FOLLOWER]
    assert browser.arm("follower")["state"]["word"] == "Ready"


def test_the_motors_are_asked_once_per_plug_in_not_at_every_look(browser, bench):
    browser.arm("leader"), browser.arm("follower")
    for _ in range(5):
        browser.devices()
    assert len(bench.read_ports) == 2


def test_check_again_after_switching_the_power_on(browser, bench):
    bench.silent[FOLLOWER] = {1, 2, 3, 4, 5, 6}
    arm = browser.arm("follower")
    assert (arm["state"]["colour"], arm["state"]["word"]) == ("yellow", "Switch on power") and "power supply" in arm["state"]["next_step"]
    bench.silent[FOLLOWER] = set()
    assert browser.check("follower")["state"]["word"] == "Ready"


def test_the_ruler_of_the_other_arm_is_never_ready(browser, bench):
    bench.held[FOLLOWER] = LEADER_RULER
    state = browser.arm("follower")["state"]
    assert (state["colour"], state["word"]) == ("red", "Belongs to the other arm")


def test_a_replug_that_nobody_saw_is_checked_again(browser, bench):
    browser.arm("follower")
    before = len(bench.read_ports)
    bench.plugged = [adapter(LEADER), replace(adapter(FOLLOWER, "/dev/ttyACM1"), plug_in=9)]  # same port, new plug-in
    assert browser.arm("follower")["state"]["word"] == "Ready" and len(bench.read_ports) == before + 1


def test_a_replug_during_a_check_does_not_leave_the_old_result(browser, bench, monkeypatch):
    read, pulled = bench.read, []

    def pulled_once(port):
        if FOLLOWER in port and not pulled:
            pulled.append(port)
            bench.plugged = [adapter(LEADER), replace(adapter(FOLLOWER, "/dev/ttyACM1"), plug_in=9)]
            raise ConnectionError("cable pulled")
        return read(port)

    monkeypatch.setattr("rp.motors.read", pulled_once)
    browser.arm("follower")
    assert browser.arm("follower")["state"]["word"] == "Ready" and pulled


def test_a_newer_check_from_the_terminal_replaces_the_one_on_the_screen(browser, bench):
    bench.silent[FOLLOWER] = {1, 2, 3, 4, 5, 6}
    assert browser.arm("follower")["state"]["word"] == "Switch on power"
    bench.silent[FOLLOWER] = set()
    bench.run("--arm", "follower")
    assert browser.arm("follower")["state"]["word"] == "Ready"


# Who else uses the port?

@pytest.mark.parametrize("age", [60, None])
def test_if_nobody_searched_the_laptop_the_motors_wait_for_a_click(browser, bench, age):
    file = browser.folder / "state" / "port_programs"
    os.utime(file, (time.time() - age,) * 2) if age else file.unlink()
    arm = browser.arm("follower")
    assert (arm["board"]["word"], arm["state"]["word"]) == ("Found", "Not checked yet") and bench.read_ports == []
    assert browser.check("follower")["state"]["word"] == "Ready"


def test_a_port_used_by_another_program_is_left_alone(browser, bench):
    (browser.folder / "state" / "port_programs").write_text("/dev/ttyACM1 4321 lelab\n")
    arm = browser.arm("follower")
    assert arm["state"]["word"] == "Port busy" and "lelab" in arm["state"]["evidence"]
    assert not any(FOLLOWER in port for port in bench.read_ports)


def test_the_app_does_not_mistake_its_own_last_check_for_another_program(browser):
    (browser.folder / "state" / "port_programs").write_text("/dev/ttyACM1 4321 rp\n")
    assert browser.arm("follower")["state"]["word"] == "Ready"


def test_during_teleoperation_the_app_does_not_even_open_the_port(browser, bench, monkeypatch):
    opened = []
    monkeypatch.setattr("rp.motors.open_error", opened.append)
    monkeypatch.setattr(reservation, "WAIT", 0)
    with reserve(browser.folder / "state"):  # what rp teleop holds while the arms move
        state = browser.arm("follower")["state"]
    assert state["word"] == "Port busy" and "teleop" in state["evidence"] and bench.read_ports == [] and opened == []


# The Doctor log

@pytest.mark.parametrize("silent", [set(), {4, 5, 6}])
def test_the_doctor_log_shows_the_text_of_the_terminal(browser, bench, silent):
    bench.silent[FOLLOWER] = silent
    text = browser.arm("follower")["last"]["text"]
    assert "Motors and power" in text and text in bench.run("--arm", "follower").output


def test_every_check_is_kept_also_those_from_the_terminal_and_after_a_restart(browser, bench):
    browser.arm("leader"), browser.arm("follower")
    bench.open_errors["/dev/ttyACM1"] = errno.EACCES
    bench.run("--arm", "follower")
    newest, *older = Browser(browser.folder).http.get("/api/history").json()
    assert newest["part"] == "follower" and newest["result"]["word"] == "Not allowed"
    assert [e["result"]["word"] for e in older] == ["Passed", "Passed"]


# The other answers

def test_a_phone_is_listed_without_its_serial_number(browser, bench):
    bench.plugged += [PHONE, adapter(NEW, "/dev/ttyACM3")]
    answer = browser.http.get("/api/devices")
    unknown, phone = answer.json()["others"]
    assert unknown["state"]["colour"] == "yellow" and "Both roles are taken" in unknown["state"]["next_step"]
    assert phone["state"]["word"] == "Ignored" and PHONE.serial not in answer.text


def test_the_status_has_the_credits_and_the_cost_of_the_task(browser, monkeypatch):
    monkeypatch.setenv("TAX_PERCENT", "0")
    state = browser.folder / "state"
    status = browser.http.get("/api/status").json()
    assert status["costs"] is None and status["task"] == "Put the cube in the box"
    (state / "gpu.json").write_text('{"gpu": "1 x L40S", "provider": "nebius", "usd_per_hour": 2.0, "keys_known": true, '
                                    '"keys_missing": [], "checked_at": "2026-12-22T15:54:17+00:00"}')
    costs = browser.http.get("/api/status").json()["costs"]
    # 15 minutes + 3 runs of 2 to 6 hours + 1 hour, at $2 per hour
    assert (costs["low"], costs["high"]) == (14.5, 38.5) and len(costs["steps"]) == 3


def test_a_wrong_profile_is_explained(browser, bench):
    bench.file.write_text(bench.file.read_text().replace(FOLLOWER, LEADER))
    answer = browser.http.get("/api/devices")
    assert answer.status_code == 500 and "so100-fc.yaml" in answer.json()["problem"] and "same adapter" in answer.json()["detail"]


def test_other_web_pages_cannot_use_the_app(browser):
    check = "/api/check/leader"
    assert browser.http.post(check, headers={"Origin": "https://example.com"}).status_code == 403
    assert browser.http.post(check, headers={"Origin": "http://localhost:8000"}).status_code == 202
    assert browser.http.get("/api/devices", headers={"Host": "example.com"}).status_code == 400


def test_an_unknown_role_or_address_is_refused(browser):
    assert browser.http.post("/api/check/leadr").status_code == 422
    assert browser.http.get("/api/nothing").status_code == 404


def test_teleop_does_not_start_while_the_app_checks_an_arm(browser, bench, monkeypatch):
    bench.file.write_text(bench.file.read_text().replace("cameras:", "    max_step_degrees: 10\ncameras:", 1))
    monkeypatch.setattr(reservation, "WAIT", 0)
    with reserve(browser.folder / "state"):
        result = bench.run(command="teleop")
    assert result.exit_code == 1 and "another rp command uses the arms" in result.output and bench.read_ports == []
