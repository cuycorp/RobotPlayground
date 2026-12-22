"""rp devices, tested as a user types it. Only the list of USB devices and the profile folder are made up."""
import pytest
from typer.testing import CliRunner

from rp import cli, registry
from rp.registry import SerialDevice

LEADER, FOLLOWER, NEW = "5000000001", "5B00000002", "5B00000003"
PROFILE = """\
name: so100-fc
arms:
  leader:                              # the arm you move by hand
    type: so100_leader
    usb_serial: null                   # leader adapter
    calibration: so100-fc
  follower:                            # the arm that does the work
    type: so100_follower
    usb_serial: null                   # follower adapter
    calibration: so100-fc
cameras:
  wrist: null                          # empty place
task: { name: cube, instruction: "Put the cube in the box", dataset: someone/cube }
"""


def path_of(serial):
    return f"/dev/serial/by-id/usb-1a86_USB_Single_Serial_{serial}-if00"


def adapter(serial, tty="/dev/ttyACM0"):
    return SerialDevice(usb_id="1a86:55d3", serial=serial, port=path_of(serial), tty=tty, driver="cdc_acm")


PHONE = SerialDevice(usb_id="18d1:4ee7", serial="PHONE123", port="/dev/serial/by-id/usb-Phone-if01", tty="/dev/ttyACM5")
OTHER = SerialDevice(usb_id="0403:6001", serial="FTDI123", port="/dev/serial/by-id/usb-FTDI-if00", tty="/dev/ttyUSB0")


class Desk:
    """What is plugged in, the saved profile, and the command."""

    def __init__(self, folder):
        self.file = folder / "profiles" / "so100-fc.yaml"
        self.file.parent.mkdir()
        self.file.write_text(PROFILE)
        self.plugged = []

    def has_roles(self, leader=None, follower=None):
        text = PROFILE
        for role, serial in (("leader", leader), ("follower", follower)):
            if serial:
                text = text.replace(f"usb_serial: null                   # {role}", f'usb_serial: "{serial}"  # {role}')
        self.file.write_text(text)

    def run(self, *args):
        return CliRunner().invoke(cli.app, ["devices", *args])


@pytest.fixture
def desk(tmp_path, monkeypatch):
    desk = Desk(tmp_path)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setenv("RP_ROBOT", "so100-fc")
    monkeypatch.setattr(registry, "serial_devices", lambda: desk.plugged)
    return desk


def block(output, title):
    """The lines printed under one title, up to the next empty line."""
    return output.split(title, 1)[1].split("\n\n", 1)[0]


# Listing

def test_both_boards_found_with_their_full_port(desk):
    desk.has_roles(LEADER, FOLLOWER)
    desk.plugged = [adapter(LEADER), adapter(FOLLOWER, "/dev/ttyACM1")]
    result = desk.run()
    assert result.exit_code == 0
    for title, serial in (("Leader", LEADER), ("Follower", FOLLOWER)):
        text = block(result.output, title)
        assert "✔ Found" in text and path_of(serial) in text and "1a86:55d3" in text


def test_roles_stay_when_the_cables_are_swapped(desk):
    desk.has_roles(LEADER, FOLLOWER)
    desk.plugged = [adapter(FOLLOWER, "/dev/ttyACM0"), adapter(LEADER, "/dev/ttyACM1")]
    output = desk.run().output
    assert path_of(LEADER) in block(output, "Leader") and "/dev/ttyACM1" in block(output, "Leader")
    assert path_of(FOLLOWER) in block(output, "Follower")


def test_only_the_unplugged_arm_is_not_found(desk):
    desk.has_roles(LEADER, FOLLOWER)
    desk.plugged = [adapter(LEADER)]
    result = desk.run()
    assert result.exit_code == 1
    assert "✘ Not found" in block(result.output, "Follower") and "another cable" in block(result.output, "Follower")
    assert "Not found" not in block(result.output, "Leader")


def test_motors_and_calibration_are_not_checked_yet(desk):
    desk.has_roles(LEADER, FOLLOWER)
    desk.plugged = [adapter(LEADER), adapter(FOLLOWER)]
    output = desk.run().output
    for title in ("Leader", "Follower"):
        assert block(output, title).count("○ Not checked yet") == 2
    assert "Ready" not in output


def test_a_role_without_an_adapter_shows_the_command(desk):
    desk.has_roles(leader=LEADER)
    desk.plugged = [adapter(LEADER)]
    result = desk.run()
    assert result.exit_code == 0
    assert "✋ Assign a role" in block(result.output, "Follower")
    assert "make assign ROLE=follower" in block(result.output, "Follower")


def test_an_adapter_without_a_role_is_listed(desk):
    desk.has_roles(leader=LEADER)
    desk.plugged = [adapter(LEADER), adapter(NEW)]
    text = block(desk.run().output, "Adapter without a role")
    assert "✋ Assign a role" in text and path_of(NEW) in text and "make assign ROLE=follower" in text


def test_a_third_adapter_is_not_told_to_take_a_role_that_is_taken(desk):
    desk.has_roles(LEADER, FOLLOWER)
    desk.plugged = [adapter(LEADER), adapter(FOLLOWER), adapter(NEW)]
    text = block(desk.run().output, "Adapter without a role")
    assert "make assign" not in text and "Both roles are taken" in text


def test_phones_and_other_serial_devices_are_ignored(desk):
    desk.plugged = [PHONE, OTHER]
    output = desk.run().output
    assert "PHONE123" not in output and "FTDI123" not in output
    assert "No adapter is plugged in" in output


def test_nothing_plugged_in_is_explained(desk):
    result = desk.run()
    assert result.exit_code == 0
    assert "No adapter is plugged in" in result.output


def test_one_adapter_cannot_hold_both_roles(desk):
    desk.has_roles(LEADER, LEADER)
    assert_refused(desk.run(), "same adapter", "so100-fc.yaml")


def test_a_board_without_a_stable_port_is_not_green(desk):
    desk.has_roles(leader=LEADER)
    desk.plugged = [SerialDevice(usb_id="1a86:55d3", serial=LEADER, port=None, tty="/dev/ttyACM0")]
    result = desk.run()
    text = block(result.output, "Leader")
    assert result.exit_code == 1 and "✘ No stable port" in text and "Found" not in text


def test_a_serial_number_without_quotes_is_explained(desk):
    desk.file.write_text(PROFILE.replace("usb_serial: null", f"usb_serial: {LEADER}", 1))
    assert_refused(desk.run(), "so100-fc.yaml", "arms.leader.usb_serial", "quotes")


# Assigning a role

def saved(desk, serial, role):
    """The profile text we expect: only one value is different."""
    return desk.replace(f"usb_serial: null                   # {role}", f'usb_serial: "{serial}"                   # {role}')


def assert_refused(result, *words):
    assert isinstance(result.exception, SystemExit) and result.exit_code != 0  # a message, not a crash
    for word in words:
        assert word.lower() in " ".join(result.output.lower().split())


def test_first_the_leader_then_the_follower(desk):
    desk.plugged = [PHONE, adapter(LEADER)]
    result = desk.run("--assign", "leader")
    assert result.exit_code == 0 and "Saved" in result.output and LEADER in result.output

    desk.plugged.append(adapter(FOLLOWER, "/dev/ttyACM1"))
    assert desk.run("--assign", "follower").exit_code == 0

    output = desk.run().output
    assert path_of(LEADER) in block(output, "Leader") and path_of(FOLLOWER) in block(output, "Follower")


def test_saving_changes_one_value_and_keeps_the_comments(desk):
    desk.plugged = [adapter(FOLLOWER)]
    desk.run("--assign", "follower")
    assert desk.file.read_text() == saved(PROFILE, FOLLOWER, "follower")


@pytest.mark.parametrize("empty", ["usb_serial:", "usb_serial: ~", 'usb_serial: ""'])
def test_saving_accepts_every_way_to_write_an_empty_value(desk, empty):
    desk.file.write_text(PROFILE.replace("usb_serial: null", empty))
    desk.plugged = [adapter(LEADER)]
    assert desk.run("--assign", "leader").exit_code == 0
    assert path_of(LEADER) in block(desk.run().output, "Leader")


def test_several_adapters_without_a_role_are_refused(desk):
    desk.plugged = [adapter(LEADER), adapter(FOLLOWER)]
    assert_refused(desk.run("--assign", "leader"), "More than one adapter without a role", "unplug")
    assert desk.file.read_text() == PROFILE


@pytest.mark.parametrize("plugged", [[], [PHONE]])
def test_no_adapter_is_refused(desk, plugged):
    desk.plugged = plugged
    assert_refused(desk.run("--assign", "leader"), "cable")
    assert desk.file.read_text() == PROFILE


def test_an_adapter_with_a_role_is_named_and_not_reused(desk):
    desk.has_roles(leader=LEADER)
    before = desk.file.read_text()
    desk.plugged = [adapter(LEADER)]
    assert_refused(desk.run("--assign", "follower"), "leader", "cable")
    assert desk.file.read_text() == before


def test_a_role_is_never_replaced_silently(desk):
    desk.has_roles(leader=LEADER)
    before = desk.file.read_text()
    desk.plugged = [adapter(NEW)]
    assert_refused(desk.run("--assign", "leader"), LEADER, "usb_serial", "null")
    assert desk.file.read_text() == before


def test_an_unknown_role_shows_the_two_valid_words(desk):
    desk.plugged = [adapter(LEADER)]
    assert_refused(desk.run("--assign", "leadr"), "leader", "follower")
    assert desk.file.read_text() == PROFILE


def test_a_profile_without_the_line_is_explained(desk):
    text = PROFILE.replace("    usb_serial: null                   # leader adapter\n", "")
    desk.file.write_text(text)
    desk.plugged = [adapter(LEADER)]
    assert_refused(desk.run("--assign", "leader"), "usb_serial: null")
    assert desk.file.read_text() == text
