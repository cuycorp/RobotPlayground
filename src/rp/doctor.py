"""Doctor module: where does the connection to an arm or a camera break? It checks link by link and stops at the first problem."""
from __future__ import annotations

import errno
import itertools
import os
from collections.abc import Iterable, Iterator
from dataclasses import replace
from pathlib import Path

from rp import calibration, cameras, checks, history, motors, registry, reservation
from rp.checks import Check
from rp.profile import Camera, Profile, Role
from rp.registry import LocatedArm
from rp.reservation import reserve

LINKS = ("Cable and USB", "Driver", "Permission", "Identity", "Port free", "Motors and power", "Calibration")
CAMERA_LINKS = ("Phone", "Camera device", "Picture", "Speed")
# While the arms are reserved for us, no rp command can use them: a row with this name is from a moment ago.
OURSELVES = "rp"


def check_and_keep(robot: Profile, role: Role, programs: str | None, state: Path) -> history.Entry:
    """Check one arm, alone on its port, and save the result in the history."""
    with reserve(state) as ours:
        return history.save(state, role, examine(robot, role, programs, ours))


def examine(robot: Profile, role: Role, programs: str | None, ours: bool) -> list[Check]:
    """One result per link. `programs`: who uses the ports on the laptop; None if nobody looked.
    `ours`: the arms are reserved for this command."""
    arm = registry.locate(robot, registry.adapters())[role]
    return _until_a_problem(_chain(arm, registry.adapters_on_usb(), programs, ours, calibration.files(robot)), LINKS)


def check_camera_and_keep(robot: Profile, name: str, phone: str | None, state: Path) -> history.Entry | None:
    """Check one camera and save the result. None if its place is empty."""
    camera = robot.cameras[name]
    if camera is None:
        return None
    with reserve(state, reservation.camera(name)) as ours:
        return history.save(state, name, examine_camera(camera, phone, ours))


def examine_camera(camera: Camera, phone: str | None, ours: bool) -> list[Check]:
    """`phone`: the word of adb, None if nobody looked; the picture is then checked without it."""
    known = camera.source == "phone" and phone is not None
    chain = _camera_chain(camera, ours)
    if known:
        return _until_a_problem(itertools.chain([checks.phone(phone)], chain), CAMERA_LINKS)
    return _until_a_problem(chain, CAMERA_LINKS[1:])


def title(part: str) -> str:
    return Role(part).title if part in list(Role) else f"{part.capitalize()} camera"


def command(part: str) -> str:
    return f"make doctor {'ARM' if part in list(Role) else 'CAMERA'}={part}"


def _until_a_problem(chain: Iterable[Check], names: tuple[str, ...]) -> list[Check]:
    results = []
    for check in chain:
        results.append(check)
        if check.colour != "green":
            break
    return results + [Check(name, "grey", "Waiting", "the checks above come first") for name in names[len(results):]]


def _camera_chain(camera: Camera, ours: bool) -> Iterator[Check]:
    yield checks.camera_device(camera, cameras.open_error(camera.device))
    if not ours:
        yield checks.camera_reserved()
        return
    try:
        look = cameras.measure(camera)
    except cameras.Failed as problem:
        yield checks.no_picture(camera, problem)
        return
    yield checks.picture(camera, look)
    yield checks.speed(camera, look)


def _chain(arm: LocatedArm, on_usb: list[str], programs: str | None, ours: bool, files: dict[Role, Path]) -> Iterator[Check]:
    """Lazy: a link is only tested when the one before it passed."""
    if not arm.usb_serial or (not arm.adapter and arm.usb_serial not in on_usb):
        yield replace(checks.board(arm), name=LINKS[0])
        return
    yield Check(LINKS[0], "green", "Passed", f"looked on USB, like lsusb: found serial number {arm.usb_serial}, USB id {registry.ADAPTER_USB_ID}")

    adapter = arm.adapter
    if not adapter:
        yield Check(LINKS[1], "red", "No serial port", "Linux sees the adapter, but made no /dev/ttyACM for it",
                    "Plug the cable in again and read: journalctl -k -n 50 | grep cdc_acm")
        return
    yield Check(LINKS[1], "green", "Passed", f"{adapter.driver} made {adapter.tty}")

    if not ours:  # do not even open the port: an arm may be moving
        yield Check(LINKS[2], "red", "Port busy", "not opened: another rp command uses the arms, for example make teleop",
                    "Wait until it ends, or stop it with Ctrl-C. Then check again")
        return
    error = motors.open_error(adapter.tty)
    yield _permission(adapter.tty, error)
    yield _identity(arm)
    yield _port_free(adapter.tty, error, programs)
    yield _motors(adapter.port)
    yield _calibration(arm.role, adapter.port, files)


def _permission(tty: str, error: int | None) -> Check:
    if error in (None, errno.EBUSY):  # busy is a later link: Linux did allow us to try
        return Check(LINKS[2], "green", "Passed", f"open {tty} to read and write: allowed")
    step = {errno.EACCES: 'The container needs the group dialout: check group_add "20" in compose.yaml',
            errno.EPERM: "Docker blocks the device: check the 166 line in device_cgroup_rules in compose.yaml",
            }.get(error, "Plug the cable in again and wait two seconds")
    word = "Not allowed" if error in (errno.EACCES, errno.EPERM) else "Does not open"
    return Check(LINKS[2], "red", word, f"open {tty}: {os.strerror(error)}", step)


def _identity(arm: LocatedArm) -> Check:
    board = checks.board(arm)  # also catches a missing /dev/serial/by-id name
    if board.colour != "green":
        return replace(board, name=LINKS[3])
    return Check(LINKS[3], "green", "Passed", f"this is the {arm.role}: {arm.adapter.port}")


def _port_free(tty: str, error: int | None, programs: str | None) -> Check:
    rows = [row.split(maxsplit=2) for row in (programs or "").splitlines()]
    users = [f"{name} (process {pid})" for port, pid, name in rows if port == tty and name != OURSELVES]
    if users or error == errno.EBUSY:
        who = ", ".join(users) or "a program that locked the port"
        return Check(LINKS[4], "red", "Port busy", f"{tty} is used by {who}", f"Close that program. To see it: fuser -v {tty}")
    if programs is None:
        return Check(LINKS[4], "green", "Opens", "the laptop was not searched for programs that use it; make doctor does that")
    return Check(LINKS[4], "green", "Free", f"fuser {tty}: none of your programs uses it")


def _motors(port: str) -> Check:
    try:
        answers = motors.read(port)
    except OSError as error:  # ConnectionError is one too
        return _connection_lost(LINKS[5], str(error).strip() or type(error).__name__)
    # A lost cable and a silent motor give the same error, so look whether the port is still there.
    if any(a.volts is None for a in answers) and (error := motors.open_error(port)):
        return _connection_lost(LINKS[5], f"open {port}: {os.strerror(error)}")
    return checks.motors(answers)


def _calibration(role: Role, port: str, files: dict[Role, Path]) -> Check:
    try:
        held = motors.read_calibration(port)
    except (OSError, RuntimeError) as error:
        return _connection_lost(LINKS[6], str(error).strip() or type(error).__name__)
    try:
        own, other = calibration.load(files[role]), calibration.load(files[role.other])
    except ValueError as error:
        return Check(LINKS[6], "yellow", "Calibrate now", str(error), f"make calibrate ROLE={role}")
    return checks.calibration(role, held, own, other, files[role])


def _connection_lost(link: str, evidence: str) -> Check:
    return Check(link, "red", "Connection lost", evidence.splitlines()[0],
                 "Check the USB cable, then run the check again")
