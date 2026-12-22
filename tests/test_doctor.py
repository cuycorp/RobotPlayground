"""rp doctor, tested as a user types it. Only the hardware is made up: USB, the port and the motors."""
import errno
import json

import pytest
from test_devices import FOLLOWER, LEADER, PROFILE, adapter, block
from typer.testing import CliRunner

from rp import calibration, cli, motors, registry
from rp.motors import Answer

NAMES = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
# The follower's file on 2026-12-22, and the leader's: homing offset, lowest and highest number of each joint.
FOLLOWER_RULER = dict(zip(NAMES, [(133, 769, 3032), (-55, 915, 3301), (-770, 814, 3079), (-223, 742, 3288), (-368, 0, 4095), (-701, 1996, 3506)]))
LEADER_RULER = dict(zip(NAMES, [(-448, 721, 3085), (-1943, 779, 3251), (-21, 995, 3200), (610, 614, 3039), (-574, 0, 4095), (997, 1970, 3076)]))
FILES = {LEADER: "teleoperators/so_leader/so100-fc.json", FOLLOWER: "robots/so_follower/so100-fc.json"}


class Bench:
    def __init__(self, file, rulers):
        self.file, self.rulers = file, rulers
        self.held = {LEADER: LEADER_RULER, FOLLOWER: FOLLOWER_RULER}  # what the motors hold
        for serial, ruler in self.held.items():
            self.save_file(serial, ruler)
        self.plugged = [adapter(LEADER), adapter(FOLLOWER, "/dev/ttyACM1")]
        self.usb = [LEADER, FOLLOWER]
        self.open_errors = {}  # tty -> errno
        self.silent = {LEADER: set(), FOLLOWER: set()}
        self.volts = 5.0
        self.odd_volts = {}  # motor number -> another voltage
        self.read_ports = []

    def read(self, port):
        self.read_ports.append(port)
        serial = next(s for s in self.silent if s in port)
        return [Answer(i, name, None if i in self.silent[serial] else self.odd_volts.get(i, self.volts)) for i, name in enumerate(NAMES, 1)]

    def save_file(self, serial, ruler):
        """The same layout as a file written by LeRobot 0.7.0."""
        path = self.rulers / FILES[serial]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({name: {"id": i, "drive_mode": 0, "homing_offset": offset, "range_min": low, "range_max": high}
                                    for i, (name, (offset, low, high)) in enumerate(ruler.items(), 1)}))

    def read_calibration(self, port):
        return self.held[next(s for s in self.held if s in port)]

    def run(self, *args, command="doctor"):
        return CliRunner().invoke(cli.app, [command, *args])


@pytest.fixture
def bench(tmp_path, monkeypatch):
    file = tmp_path / "profiles" / "so100-fc.yaml"
    file.parent.mkdir()
    file.write_text(PROFILE.replace("usb_serial: null", f'usb_serial: "{LEADER}"', 1)
                           .replace("usb_serial: null", f'usb_serial: "{FOLLOWER}"', 1))
    bench = Bench(file, tmp_path / "calibration")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setenv("RP_ROBOT", "so100-fc")
    monkeypatch.setenv("RP_PORT_PROGRAMS", "")  # the laptop was searched: no program uses a port
    monkeypatch.setattr(registry, "serial_devices", lambda: bench.plugged)
    monkeypatch.setattr(registry, "adapters_on_usb", lambda: bench.usb)
    monkeypatch.setattr(motors, "open_error", lambda tty: bench.open_errors.get(tty))
    monkeypatch.setattr(motors, "read", bench.read)
    monkeypatch.setattr(motors, "read_calibration", bench.read_calibration)
    monkeypatch.setattr(calibration, "root", lambda: bench.rulers)
    return bench


def line(text, name):
    return next(row for row in text.splitlines() if name in row)


def assert_stops_at(result, title, name, word, *hints):
    """This check shows the problem, and every later check waits."""
    text = block(result.output, title)
    assert word in line(text, name)
    for hint in hints:
        assert hint in text
    assert "○ Waiting" in text.split(name, 1)[1] and "✔" not in text.split(name, 1)[1]


# The connection chain

def test_the_first_five_checks_pass_with_their_evidence(bench):
    text = block(bench.run().output, "Follower")
    assert text.count("✔") >= 5
    for evidence in (FOLLOWER, "cdc_acm", "/dev/ttyACM1", "/dev/serial/by-id/"):
        assert evidence in text


def test_an_unplugged_arm_stops_at_the_cable_and_the_other_is_still_checked(bench):
    bench.plugged, bench.usb = [adapter(LEADER)], [LEADER]
    result = bench.run()
    assert result.exit_code == 1
    assert_stops_at(result, "Follower", "Cable and USB", "✘ Not found", "another cable")
    assert len(bench.read_ports) == 1 and LEADER in bench.read_ports[0]


def test_an_adapter_without_a_serial_port_stops_at_the_driver(bench):
    bench.plugged = [adapter(LEADER)]
    result = bench.run()
    assert result.exit_code == 1
    assert_stops_at(result, "Follower", "Driver", "✘ No serial port", "journalctl")


@pytest.mark.parametrize("error, hint", [(errno.EACCES, "dialout"), (errno.EPERM, "device_cgroup_rules")])
def test_a_refused_port_stops_at_the_permission(bench, error, hint):
    bench.open_errors["/dev/ttyACM1"] = error
    result = bench.run()
    assert result.exit_code == 1
    assert_stops_at(result, "Follower", "Permission", "✘ Not allowed", hint)


def test_a_role_without_an_adapter_shows_the_command(bench):
    bench.file.write_text(bench.file.read_text().replace(f'"{FOLLOWER}"', "null"))
    result = bench.run()
    assert result.exit_code == 0
    assert_stops_at(result, "Follower", "Cable and USB", "✋ Assign a role", "make assign ROLE=follower")


def test_a_locked_port_is_busy(bench):
    bench.open_errors["/dev/ttyACM1"] = errno.EBUSY
    result = bench.run()
    assert result.exit_code == 1
    assert_stops_at(result, "Follower", "Port free", "✘ Port busy", "fuser -v /dev/ttyACM1")
    assert not any(FOLLOWER in port for port in bench.read_ports)


def test_a_program_on_the_laptop_is_named_and_the_motors_are_left_alone(bench, monkeypatch):
    monkeypatch.setenv("RP_PORT_PROGRAMS", "/dev/ttyACM1 4321 lelab\n/dev/ttyACM10 99 unrelated")
    result = bench.run()
    assert_stops_at(result, "Follower", "Port free", "✘ Port busy", "lelab", "4321")
    assert "unrelated" not in result.output
    assert not any(FOLLOWER in port for port in bench.read_ports)


def test_without_a_search_on_the_laptop_the_port_is_not_called_free(bench, monkeypatch):
    monkeypatch.delenv("RP_PORT_PROGRAMS")
    row = line(block(bench.run().output, "Follower"), "Port free")
    assert "✔ Opens" in row and "make doctor" in row


def test_a_cable_pulled_during_the_check_is_explained(bench, monkeypatch):
    def pulled(port):
        raise ConnectionError("port lost")
    monkeypatch.setattr(motors, "read", pulled)
    result = bench.run()
    assert isinstance(result.exception, SystemExit) and result.exit_code == 1
    assert "✘ Connection lost" in block(result.output, "Follower")


def test_a_cable_lost_halfway_is_not_a_power_problem(bench):
    bench.silent[FOLLOWER] = {4, 5, 6}
    bench.open_errors[adapter(FOLLOWER).port] = errno.ENOENT
    result = bench.run()
    assert result.exit_code == 1 and "✘ Connection lost" in block(result.output, "Follower")


def test_only_one_arm_can_be_checked(bench):
    output = bench.run("--arm", "follower").output
    assert "Follower" in output and "Leader" not in output
    assert len(bench.read_ports) == 1 and FOLLOWER in bench.read_ports[0]


def test_every_motor_is_listed_with_its_voltage(bench):
    bench.silent[FOLLOWER] = {3}
    text = block(bench.run().output, "Follower")
    assert "1 shoulder_pan 5.0 V" in text and "3 elbow_flex no answer" in text


# The verdict on the motors

def test_six_motors_with_a_healthy_voltage_are_green(bench):
    result = bench.run()
    assert result.exit_code == 0
    assert "✔ 6 of 6 answer" in block(result.output, "Follower")


def test_no_answer_at_all_means_switch_on_the_power(bench):
    bench.silent[FOLLOWER] = {1, 2, 3, 4, 5, 6}
    text = block(bench.run().output, "Follower")
    assert "✋ Switch on power" in text


def test_the_first_missing_motor_is_named(bench):
    bench.silent[FOLLOWER] = {4, 5, 6}
    result = bench.run()
    text = block(result.output, "Follower")
    assert result.exit_code == 1
    assert "✘ Motor missing" in text and "cable to motor 4 (wrist_flex)" in text.split("Next step", 1)[1]


def test_a_silent_motor_in_the_middle_does_not_blame_the_cable(bench):
    bench.silent[FOLLOWER] = {3}
    step = block(bench.run().output, "Follower").split("Next step", 1)[1]
    assert "elbow_flex" in step and "motors after it do answer" in step


@pytest.mark.parametrize("volts", [4.5, 5.7, 6.0])
def test_a_small_difference_from_5_volts_is_accepted(bench, volts):
    bench.volts = volts
    assert "✔ 6 of 6 answer" in block(bench.run().output, "Follower")


@pytest.mark.parametrize("volts", [4.4, 6.1, 7.4])
def test_one_motor_with_a_strange_voltage_is_enough_for_a_warning(bench, volts):
    bench.odd_volts = {4: volts}
    result = bench.run()
    text = block(result.output, "Follower")
    assert result.exit_code == 0
    assert "✋ Check the voltage" in text and f"wrist_flex {volts} V" in text and "4.5 to 6.0 V" in text


# Calibration: do the motors hold the numbers of this arm's file?

def test_motors_that_hold_their_own_file_match(bench):
    result = bench.run()
    assert result.exit_code == 0
    for title in ("Leader", "Follower"):
        assert "✔ Matches" in line(block(result.output, title), "Calibration")


def test_an_arm_with_the_ruler_of_the_other_arm_is_stopped(bench):
    bench.held[FOLLOWER] = LEADER_RULER
    result = bench.run()
    text = block(result.output, "Follower")
    assert result.exit_code == 1
    assert "✘ Belongs to the other arm" in line(text, "Calibration") and "ENTER" in text
    assert "✔ Matches" in block(result.output, "Leader")


def test_the_same_file_for_both_arms_is_never_a_match(bench):
    bench.held[FOLLOWER] = LEADER_RULER
    bench.save_file(FOLLOWER, LEADER_RULER)
    result = bench.run()
    assert result.exit_code == 1 and "✔ Matches" not in result.output


def test_motors_that_match_neither_file_need_a_calibration(bench):
    bench.held[FOLLOWER] = FOLLOWER_RULER | {"elbow_flex": (-840, 879, 3156)}
    result = bench.run()
    text = block(result.output, "Follower")
    assert result.exit_code == 0
    row = line(text, "Calibration")
    assert "✋ Calibrate now" in row and "elbow_flex" in row and "wrist_flex" not in row
    assert "make calibrate ROLE=follower" in text


def test_an_arm_without_a_file_needs_a_calibration(bench):
    (bench.rulers / FILES[LEADER]).unlink()
    text = block(bench.run().output, "Leader")
    assert "✋ Calibrate now" in text and FILES[LEADER] in text and "make calibrate ROLE=leader" in text


def test_a_damaged_file_is_explained(bench):
    (bench.rulers / FILES[LEADER]).write_text("{")
    result = bench.run()
    assert "✋ Calibrate now" in block(result.output, "Leader") and "cannot be read" in result.output


def test_calibration_waits_until_the_motors_answer(bench):
    bench.silent[FOLLOWER] = {3}
    assert "○ Waiting" in line(block(bench.run().output, "Follower"), "Calibration")
