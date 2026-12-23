"""Watch module: the arms and the cameras as they are now, for the screens.

USB is looked at on every call, which opens no port. The motors are asked only after an arm was plugged in, and when
the user presses Check again. A camera is read while a screen is open, and given up when a command wants it.
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from rp import cameras, checks, doctor, history, registry, reservation
from rp.checks import Check
from rp.profile import Camera, Profile, Role
from rp.registry import SerialDevice
from rp.reservation import reserve, someone_waits

if TYPE_CHECKING:
    from numpy import ndarray

PORT_PROGRAMS = "port_programs"  # written every second by scripts/watch_ports.sh
PHONE = "phone"  # the word of adb about the phone, also from scripts/watch_ports.sh
CAMERA_REQUEST, CAMERA_CONNECTION = "camera_request", "camera_connection"  # to and from the same script
TOO_OLD = 5  # seconds
NOBODY_LOOKS = 3  # seconds without a question from a screen; then the camera is closed
PAUSE = 0.5  # seconds before a camera is tried again; also the moment in which a waiting command can take it


@dataclass(frozen=True)
class ArmNow:
    role: Role
    usb_serial: str | None
    adapter: SerialDevice | None
    board: Check
    state: Check  # the verdict for the whole arm
    last: history.Entry | None  # the last check since this plug-in
    checking: bool


class Watch:
    def __init__(self, state: Path) -> None:
        self._state = state
        self._lock = threading.Lock()
        self._one_by_one = ThreadPoolExecutor(max_workers=1)
        self._plugged: dict[Role, SerialDevice | None] = {}
        self._outdated: dict[Role, int] = {}  # results up to this number are about another plug-in
        self._checking: set[Role] = set()

    def arms(self, robot: Profile) -> list[ArmNow]:
        located = registry.locate(robot, registry.adapters())
        with self._lock:
            for role, arm in located.items():
                if role in self._plugged and self._plugged[role] == arm.adapter:
                    continue
                self._plugged[role] = arm.adapter
                self._forget(role)
                self._start_by_itself(robot, role)
            return [self._now(role, arm) for role, arm in located.items()]

    def check(self, robot: Profile, role: Role) -> None:
        with self._lock:
            self._start(robot, role)

    def _now(self, role: Role, arm: registry.LocatedArm) -> ArmNow:
        board, checking = checks.board(arm), role in self._checking
        newest = history.latest(self._state, 1, role)  # also a check from the terminal
        last = newest[0] if newest and newest[0].id > self._outdated[role] else None
        return ArmNow(role, arm.usb_serial, arm.adapter, board, checks.arm(board, last and last.links, checking), last, checking)

    def _forget(self, role: Role) -> None:
        newest = history.latest(self._state, 1, role)
        self._outdated[role] = newest[0].id if newest else 0

    def _start_by_itself(self, robot: Profile, role: Role) -> None:
        """Only if the laptop was searched: otherwise another program may be moving the arm."""
        if port_programs(self._state) is not None:
            self._start(robot, role)

    def _start(self, robot: Profile, role: Role) -> None:
        if role not in self._checking:
            self._checking.add(role)
            self._one_by_one.submit(self._check, robot, role)

    def _check(self, robot: Profile, role: Role) -> None:
        with self._lock:
            before = self._plugged.get(role)
        try:
            doctor.check_and_keep(robot, role, port_programs(self._state), self._state)
        except Exception:  # the screen then says "Not checked yet"; the terminal shows why
            logging.getLogger("uvicorn.error").exception("The check of the %s failed", role)
        with self._lock:
            self._checking.discard(role)
            if self._plugged.get(role) != before:  # the cable was moved in the meantime
                self._forget(role)
                self._start_by_itself(robot, role)


@dataclass(frozen=True)
class CameraNow:
    name: str
    camera: Camera | None  # None = an empty place
    state: Check
    has_picture: bool = False  # also a black one, so that you see what is wrong
    can_connect: bool = False  # there is no picture, and the laptop can start one


class CameraWatch:
    def __init__(self, state: Path) -> None:
        self._state = state
        self._lock = threading.Lock()
        self._wanted: dict[str, tuple[Camera, float]] = {}  # what a screen asked for, and when
        self._reading: set[str] = set()
        self._seen: dict[str, tuple[list[Check], ndarray | None]] = {}  # the newest checks and picture

    def cameras(self, robot: Profile) -> list[CameraNow]:
        return [self._look(name, camera) if camera else CameraNow(name, None, checks.camera_not_installed())
                for name, camera in robot.cameras.items()]

    def picture(self, name: str) -> bytes | None:
        """The newest picture as JPEG. None if there is no picture now."""
        with self._lock:
            _, picture = self._seen.get(name, ([], None))
        return None if picture is None else cameras.jpeg(picture)

    def connect(self, camera: Camera | None) -> bool:
        """Ask the laptop to connect the phone. False if nobody there would do it."""
        if not camera or camera.source != "phone" or not connection(self._state):
            return False
        (self._state / CAMERA_CONNECTION).write_text("connecting\n")  # the screen shows it at once
        (self._state / CAMERA_REQUEST).touch()
        return True

    def _look(self, name: str, camera: Camera) -> CameraNow:
        with self._lock:
            self._wanted[name] = camera, time.monotonic()
            if name not in self._reading:
                self._reading.add(name)
                threading.Thread(target=self._read, args=(name, camera), daemon=True).start()
            links, picture = self._seen.get(name, ([checks.camera_opening()], None))
        answer = phone(self._state) if camera.source == "phone" else None
        phone_check = [checks.phone(answer)] if answer else []
        connected = not checks.first_problem(phone_check)
        laptop = connection(self._state) if camera.source == "phone" and picture is None else None
        if laptop and links not in ([checks.camera_opening()], [checks.camera_reserved()]):
            problem = checks.connection(laptop)
            return CameraNow(name, camera, checks.camera(phone_check + ([problem] if problem else links)), can_connect=True)
        return CameraNow(name, camera, checks.camera(phone_check + links), connected and picture is not None)

    def _still_wanted(self, name: str, camera: Camera) -> bool:
        with self._lock:
            wanted, asked = self._wanted[name]
        return wanted == camera and time.monotonic() - asked < NOBODY_LOOKS

    def _read(self, name: str, camera: Camera) -> None:
        try:
            while self._still_wanted(name, camera):
                with reserve(self._state, reservation.camera(name), wait=0) as ours:
                    if ours:
                        self._read_until_wanted_elsewhere(name, camera)
                    else:
                        self._keep(name, [checks.camera_reserved()])
                time.sleep(PAUSE)
        except Exception:  # the screen then says "Checking"; the terminal shows why
            logging.getLogger("uvicorn.error").exception("Reading the camera %s failed", name)
        finally:
            with self._lock:
                self._reading.discard(name)
                self._seen.pop(name, None)

    def _read_until_wanted_elsewhere(self, name: str, camera: Camera) -> None:
        device = checks.camera_device(camera, cameras.open_error(camera.device))
        if device.colour != "green":
            return self._keep(name, [device])
        try:
            with cameras.opened(camera) as reading:
                while self._still_wanted(name, camera) and not someone_waits(self._state, reservation.camera(name)):
                    picture = reading.next()
                    if look := reading.look(picture):
                        self._keep(name, [device, checks.picture(camera, look), checks.speed(camera, look)], picture)
        except cameras.Failed as problem:
            self._keep(name, [device, checks.no_picture(camera, problem)])

    def _keep(self, name: str, links: list[Check], picture: ndarray | None = None) -> None:
        with self._lock:
            self._seen[name] = links, picture


def port_programs(state: Path) -> str | None:
    """Which laptop programs use a port. None if nobody looked in the last seconds."""
    return _fresh(state / PORT_PROGRAMS)


def phone(state: Path) -> str | None:
    """The word of adb about the phone. None if nobody looked in the last seconds."""
    return (_fresh(state / PHONE) or "").strip() or None


def connection(state: Path) -> str | None:
    """How the last press on Connect went. None if the laptop does not listen."""
    return (_fresh(state / CAMERA_CONNECTION) or "").strip() or None


def _fresh(file: Path) -> str | None:
    try:
        return file.read_text() if time.time() - file.stat().st_mtime < TOO_OLD else None
    except FileNotFoundError:
        return None
