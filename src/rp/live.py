"""Live module: what a running session shows on the screens, and which button was pressed there.

The session and the app can be in two containers. They share only the folder state/, so both sides are small files.
"""
from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from rp import cameras
from rp.checks import Check

if TYPE_CHECKING:
    from numpy import ndarray

FILE = "session.json"
BUTTON = "session_button"
EVERY = 0.2  # seconds between two looks of the screens
TOO_OLD = 3  # seconds without news; then the session is gone
START, FINISH, REDO, STOP = "start", "finish", "redo", "stop"  # the buttons
ENDED = "ended"


class Live:
    """One session. A thread writes the news, so the loop that moves the arm never waits for the disk."""

    def __init__(self, state: Path, kind: str, **facts: Any) -> None:
        self.id = uuid.uuid4().hex[:8]
        self._state = state
        self._lock = threading.Lock()
        self.when_it_changes: Callable[[dict], None] | None = None  # called when a new phase begins or an episode is saved
        self._facts = {"kind": kind, "phase": "checking", "limit": None, "saved": [], "joints": [], "result": None, **facts}
        self._since = time.monotonic()  # when the phase began
        self._pictures: dict[str, ndarray] = {}
        self._buttons: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._over = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> Live:
        (self._state / BUTTON).unlink(missing_ok=True)
        self._write()
        self._thread.start()
        return self

    def __exit__(self, *_) -> None:
        self._over.set()
        self._thread.join()
        self.tell(phase=ENDED, limit=None, joints=[])
        self._write()
        for file in self._state.glob("session_*.jpg"):  # your room is private: no picture stays
            file.unlink()

    def tell(self, **facts: Any) -> None:
        with self._lock:
            if begins := facts.get("phase", self._facts["phase"]) != self._facts["phase"]:
                self._since = time.monotonic()
            self._facts.update(facts)
            now = dict(self._facts)
        if (begins or facts.get("saved")) and self.when_it_changes:
            self.when_it_changes(now)

    def show(self, pictures: dict[str, ndarray]) -> None:
        with self._lock:
            self._pictures = pictures

    def end(self, result: Check) -> None:
        self.tell(result=asdict(result))

    def press(self, button: str) -> None:
        self._buttons.put(button)

    def pressed(self) -> str | None:
        """The next button, from the screen or from the keyboard."""
        try:
            return self._buttons.get_nowait()
        except queue.Empty:
            return None

    def phase(self) -> str:
        with self._lock:
            return self._facts["phase"]

    def _run(self) -> None:
        while not self._over.wait(EVERY):
            for work in (self._look_for_a_button, self._write):
                try:
                    work()
                except OSError:  # for example a full disk. The button Stop must work until the end
                    logging.getLogger(__name__).exception("The screens may show old news")

    def _look_for_a_button(self) -> None:
        file = self._state / BUTTON
        try:
            session, button = file.read_text().split()
        except (FileNotFoundError, ValueError):
            return
        file.unlink(missing_ok=True)
        if session == self.id:  # a press meant for an earlier session does not count
            self.press(button)

    def _write(self) -> None:
        with self._lock:
            news = {"id": self.id, "seconds": round(time.monotonic() - self._since, 1), **self._facts}
            pictures = dict(self._pictures)
        for name, picture in pictures.items():
            _replace(self._state / f"session_{name}.jpg", cameras.jpeg(picture))
        _replace(self._state / FILE, json.dumps(news).encode())


def read(state: Path) -> dict | None:
    """The running session, or how the last one ended. None if there was none, or if it broke off without a word."""
    file = state / FILE
    try:
        age, news = time.time() - file.stat().st_mtime, json.loads(file.read_text())
    except (FileNotFoundError, ValueError):
        return None
    return news if news["phase"] == ENDED or age < TOO_OLD else None


def running(state: Path) -> dict | None:
    news = read(state)
    return news if news and news["phase"] != ENDED else None


def press(state: Path, button: str) -> bool:
    """A button on the screen. False if no session runs."""
    now = running(state)
    if not now:
        return False
    _replace(state / BUTTON, f"{now['id']} {button}\n".encode())
    return True


def picture(state: Path, name: str) -> bytes | None:
    """What the running session sees. It has the camera, so the app cannot read it."""
    file = state / f"session_{name}.jpg"
    try:
        return file.read_bytes() if time.time() - file.stat().st_mtime < TOO_OLD else None
    except FileNotFoundError:
        return None


def _replace(file: Path, content: bytes) -> None:
    """In one step, so nobody reads half a file."""
    new = file.with_name(f".{file.name}.{os.getpid()}")
    new.write_bytes(content)
    new.replace(file)
