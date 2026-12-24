"""Launcher module: starts a session for the app, as its own rp command.

Its own process, because only that way the web pages cannot slow down the loop that moves the arm, and a crash of one is not a crash of both.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

from rp import checks, live, watch
from rp.checks import Check

OUTPUT = "session.log"
PATIENCE = 20  # seconds for a session to let the arms go and close its files


class Launcher:
    def __init__(self, state: Path) -> None:
        self._state = state
        self._lock = threading.Lock()
        self._process: subprocess.Popen | None = None
        self._earlier: str | None = None  # the session before ours

    def start(self, arguments: list[str]) -> bool:
        """False if a session runs already, here or in a terminal."""
        with self._lock:
            if self.busy():
                return False
            self._earlier = self._news().get("id")
            facts = {"RP_PORT_PROGRAMS": watch.port_programs(self._state), "RP_PHONE": watch.phone(self._state)}
            with open(self._state / OUTPUT, "w") as output:
                self._process = subprocess.Popen(command(arguments), stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                                 env=os.environ | {name: value for name, value in facts.items() if value is not None})
            return True

    def busy(self) -> bool:
        return self._alive() or live.running(self._state) is not None

    def starting(self) -> bool:
        """Python and LeRobot are loading; the session has said nothing yet."""
        return self._alive() and self._news().get("id") == self._earlier

    def problem(self) -> Check | None:
        """Why our session ended without a word of its own."""
        if self._process is None or not self._process.poll():  # it still runs, or it ended well
            return None
        news = self._news()
        if news.get("id") != self._earlier and news.get("result"):
            return None
        lines = (self._state / OUTPUT).read_text().strip().splitlines()
        return checks.broke_off("\n".join(lines[-4:]))

    def close(self) -> None:
        """The app stops. Without this, the arm would keep its torque: Docker ends every other process without a warning."""
        if self._alive():
            self._process.terminate()  # like Ctrl-C: the arms go limp
            try:
                self._process.wait(PATIENCE)
            except subprocess.TimeoutExpired:
                self._process.kill()

    def _alive(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def _news(self) -> dict:
        return live.read(self._state) or {}


def command(arguments: list[str]) -> list[str]:
    return [sys.executable, "-m", "rp", *arguments]
