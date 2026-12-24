"""The Session screen, tested through its web addresses. The started program is real, but short: it moves nothing."""
import sys
import time

import pytest
from test_doctor import bench  # noqa: F401  (bench is a fixture)
from test_web import browser  # noqa: F401  (browser is a fixture)

from rp import launcher, recording

SESSION = """
import sys, time
from pathlib import Path
from rp import checks, live, session
state = Path(sys.argv[1])

class Arm:
    is_connected = True
    def disconnect(self):
        (state / "arms_released").touch()

with live.Live(state, "record", episodes=5) as now, session.released_at_the_end(Arm()):
    now.tell(phase="recording", limit=30, saved=[{"number": 1}])
    while (button := now.pressed()) is None:
        time.sleep(0.01)
    now.end(checks.Check("Recording", "green", "Stopped", button))
"""


@pytest.fixture
def desk(browser, tmp_path, monkeypatch):
    browser.asked = []
    browser.program = SESSION

    def command(arguments):
        browser.asked.append(arguments)
        return [sys.executable, "-c", browser.program, str(tmp_path / "state")]

    monkeypatch.setattr(launcher, "command", command)
    monkeypatch.setattr(recording, "folder", lambda dataset: tmp_path / "datasets" / dataset)
    return browser


def start(desk, **wish):
    return desk.http.post("/api/session", json=wish)


def until(desk, ready):
    for _ in range(1500):
        if ready(now := desk.http.get("/api/session").json()):
            return now
        time.sleep(0.01)
    raise AssertionError(now)


def test_a_session_is_started_shown_and_stopped(desk):
    assert start(desk, kind="record").status_code == 202
    assert desk.http.get("/api/session").json()["starting"]
    now = until(desk, lambda now: now["running"] and now["running"]["phase"] == "recording")
    assert not now["starting"] and now["saved"] == [{"number": 1}] and now["episodes"] is None
    assert start(desk, kind="replay").status_code == 409  # only one session at a time
    assert desk.http.post("/api/session/stop").status_code == 202
    assert until(desk, lambda now: now["result"])["result"]["evidence"] == "stop"
    assert desk.http.post("/api/session/stop").status_code == 409


@pytest.mark.parametrize("wish, command", [
    ({"kind": "teleop", "seconds": 60}, ["teleop", "--seconds", "60"]),
    ({"kind": "record", "episodes": 3, "seconds": 20, "ready": 5}, ["record", "--episodes", "3", "--seconds", "20", "--ready", "5"]),
    ({"kind": "replay", "episode": 2}, ["replay", "2", "--yes"]),
])
def test_the_screen_starts_the_command_of_the_terminal(desk, wish, command):
    desk.program = ""
    start(desk, **wish)
    assert desk.asked == [command]


def test_a_program_that_breaks_shows_its_last_words(desk):
    desk.program = "raise SystemExit('no space left')"
    start(desk, kind="record")
    result = until(desk, lambda now: now["result"])["result"]
    assert result["colour"] == "red" and "no space left" in result["evidence"]


def test_nothing_moves_if_the_laptop_was_not_searched(desk):
    (desk.folder / "state" / "port_programs").unlink()
    answer = start(desk, kind="teleop")
    assert answer.status_code == 409 and "make app" in answer.json()["detail"] and desk.asked == []


def test_wrong_wishes_and_other_pages_are_refused(desk):
    assert start(desk, kind="dance").status_code == 422 and start(desk, kind="record", episodes=0).status_code == 422
    assert desk.http.post("/api/session/jump").status_code == 422
    assert desk.http.post("/api/session", json={"kind": "teleop"}, headers={"Origin": "https://example.com"}).status_code == 403
    assert desk.asked == []


def test_the_arms_are_released_when_the_app_stops(desk):
    with desk.http:  # leaving it is what Ctrl-C in make app does
        start(desk, kind="record")
        until(desk, lambda now: now["running"] and now["running"]["phase"] == "recording")
    assert (desk.folder / "state" / "arms_released").exists()


def test_an_empty_dataset_and_a_damaged_one(desk, tmp_path):
    now = desk.http.get("/api/session").json()
    assert now["episodes"] == [] and now["problem"] is None and now["disk"]["name"] == "Disk" and now["running"] is None
    info = tmp_path / "datasets" / now["dataset"] / "meta" / "info.json"
    info.parent.mkdir(parents=True)
    info.write_text('{"total_episodes": 3, "fps": 30}')
    assert desk.http.get("/api/session").json()["problem"]["word"] == "Damaged"
