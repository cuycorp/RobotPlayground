"""Watch module: the arms as they are now, for the screens. USB is looked at on every call, which opens no port.

The motors are asked only after an arm was plugged in, and when the user presses Check again.
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from rp import checks, doctor, history, registry
from rp.checks import Check
from rp.profile import Profile, Role
from rp.registry import SerialDevice

PORT_PROGRAMS = "port_programs"  # written every second by scripts/watch_ports.sh
TOO_OLD = 5  # seconds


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


def port_programs(state: Path) -> str | None:
    """Which laptop programs use a port. None if nobody looked in the last seconds."""
    file = state / PORT_PROGRAMS
    try:
        return file.read_text() if time.time() - file.stat().st_mtime < TOO_OLD else None
    except FileNotFoundError:
        return None
