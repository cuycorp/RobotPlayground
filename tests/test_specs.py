"""The arm specs, tested as a user sees them: rp specs in the terminal, and the answer for the screen.

The expected degrees are the table in section 8 of the project definition, version 7.
"""
import json

import pytest
from fastapi.testclient import TestClient
from test_devices import FOLLOWER, LEADER, block
from test_doctor import FILES, NAMES, bench, line  # noqa: F401  (bench is a fixture)

from rp import specs, web

# Lowest and highest number of each joint in the calibration of 22 December 2026.
LEADER_ENDS = [(741, 2812), (367, 3136), (1264, 3472), (732, 3223), (0, 4095), (1898, 3046)]
FOLLOWER_ENDS = [(477, 3413), (1013, 3392), (703, 2980), (704, 3265), (0, 4095), (1973, 3524)]
MODEL = {"leader": [220, 200, 190, 190, 320, 87], "follower": [220, 200, 190, 190, 320, 110]}  # the last one: trigger, gripper
MEASURED = {"leader": [182, 243, 194, 219, None, 101], "follower": [258, 209, 200, 225, None, 136]}


@pytest.fixture
def arms(bench):  # noqa: F811
    for serial, ends in ((LEADER, LEADER_ENDS), (FOLLOWER, FOLLOWER_ENDS)):
        bench.save_file(serial, {name: (0, *pair) for name, pair in zip(NAMES, ends)})
    bench.plugged, bench.usb = [], []  # both arms are unplugged
    return bench


def on_screen(folder):
    return TestClient(web.create_app(folder), base_url="http://localhost:8000").get("/api/specs").json()["arms"]


def test_the_terminal_shows_the_limits_of_both_arms_without_opening_a_port(arms):
    result = arms.run(command="specs")
    assert result.exit_code == 0 and arms.read_ports == []
    for role, degrees in MEASURED.items():
        text = block(result.output, role.capitalize())
        for name, model, measured in zip(NAMES, MODEL[role], degrees):
            row = line(text, name)
            assert f"{model}°" in row
            assert f"{measured}°" in row if measured else "○ Not measured" in row


def test_the_screen_has_the_same_limits_as_the_terminal(arms, tmp_path):
    for arm in on_screen(tmp_path):
        assert [limit["measured"] for limit in arm["limits"]] == MEASURED[arm["role"]]
        assert [limit["model"] for limit in arm["limits"]] == MODEL[arm["role"]]
        assert all(high - low == limit["model"] for limit in arm["limits"] for low, high in [limit["ends"]])


def test_an_arm_without_a_calibration_says_how_to_make_one(arms, tmp_path):
    (arms.rulers / FILES[LEADER]).unlink()
    leader, follower = on_screen(tmp_path)
    assert (leader["calibration"]["colour"], leader["calibration"]["next_step"]) == ("yellow", "make calibrate ROLE=leader")
    assert {limit["check"]["word"] for limit in leader["limits"]} == {"Not measured"}
    assert follower["limits"][0]["measured"] == 258
    text = block(arms.run(command="specs").output, "Leader")
    assert "✋ Calibrate now" in text and "make calibrate ROLE=leader" in text


def test_a_damaged_calibration_is_explained_and_the_arm_is_still_shown(arms, tmp_path):
    (arms.rulers / FILES[LEADER]).write_text("{")
    leader = on_screen(tmp_path)[0]
    assert leader["calibration"]["colour"] == "yellow" and "cannot be read" in leader["calibration"]["evidence"]
    assert [limit["measured"] for limit in leader["limits"]] == [None] * 6


def test_the_wrist_turn_is_not_measured_and_needs_no_step(arms, tmp_path):
    wrist = on_screen(tmp_path)[1]["limits"][4]["check"]
    assert (wrist["colour"], wrist["word"], wrist["next_step"]) == ("grey", "Not measured", "")


def test_a_joint_that_hardly_moved_gets_a_warning(arms, tmp_path):
    file = arms.rulers / FILES[FOLLOWER]
    ruler = json.loads(file.read_text())
    ruler["elbow_flex"] |= {"range_min": 2000, "range_max": 2455}  # 40 of 190 degrees
    file.write_text(json.dumps(ruler))
    elbow, wrist = on_screen(tmp_path)[1]["limits"][2:4]
    assert elbow["measured"] == 40 and elbow["check"]["colour"] == "yellow" and "both ends" in elbow["check"]["next_step"]
    assert wrist["check"]["colour"] == "green"


def test_a_type_of_arm_without_a_spec_file_is_explained(arms, tmp_path):
    arms.file.write_text(arms.file.read_text().replace("so100_leader", "so999_leader"))
    result = arms.run(command="specs")
    assert result.exit_code == 1 and "so999" in result.output and "so100-fc.yaml" in result.output
    answer = TestClient(web.create_app(tmp_path), base_url="http://localhost:8000").get("/api/specs")
    assert answer.status_code == 500 and "so999" in answer.json()["detail"]


@pytest.mark.parametrize("arm, ends_with", [(0, ["Handle", "Trigger"]), (1, ["Fixed jaw", "Moving jaw"])])
def test_each_arm_has_its_own_last_parts_and_every_motor_sits_in_one_part(arms, tmp_path, arm, ends_with):
    spec = on_screen(tmp_path)[arm]["spec"]
    assert [part["name"] for part in spec["parts"]] == ["Base", "Shoulder", "Upper arm", "Forearm", "Wrist", *ends_with]
    assert [part["motor"] for part in spec["parts"] if part["motor"]] == NAMES
    assert {item["source"] for item in spec["facts"] + spec["sensors"] + spec["extras"]} <= set(spec["sources"])


def test_the_terminal_lists_what_each_arm_is_made_of(arms):
    output = arms.run(command="specs").output
    leader, follower = (line(block(output, role), "Made of") for role in ("Leader", "Follower"))
    assert "Handle, Trigger, 6 servomotors, Adapter board" in leader and "jaw" not in leader
    assert "Fixed jaw, Moving jaw, 6 servomotors" in follower and "2 x Table clamp" in follower


def test_a_motor_that_one_arm_has_twice_is_a_mistake(arms, tmp_path, monkeypatch):
    text = (specs.FOLDER / "so100.yaml").read_text().replace("source: cad, only: leader", "source: cad")
    (tmp_path / "so100.yaml").write_text(text)
    monkeypatch.setattr("rp.specs.FOLDER", tmp_path)
    result = arms.run(command="specs")
    assert result.exit_code == 1 and "gripper" in result.output and "arms/so100.yaml" in result.output


@pytest.mark.parametrize("text", ["name: [", "name: SO-100"])
def test_a_mistake_in_the_spec_file_names_that_file(arms, tmp_path, monkeypatch, text):
    (tmp_path / "so100.yaml").write_text(text)
    monkeypatch.setattr("rp.specs.FOLDER", tmp_path)
    result = arms.run(command="specs")
    assert result.exit_code == 1 and "arms/so100.yaml" in result.output and "profiles/" not in result.output
    answer = TestClient(web.create_app(tmp_path), base_url="http://localhost:8000").get("/api/specs")
    assert answer.status_code == 500 and "arms/so100.yaml" in answer.json()["problem"]
