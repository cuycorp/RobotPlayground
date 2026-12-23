"""Reservation module: only one rp command at a time uses the arms, or a camera, also from another container."""
from __future__ import annotations

import fcntl
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

ARMS = "arms.lock"
WAIT = 5  # seconds; a check of one arm takes less


def camera(name: str) -> str:
    """A virtual camera has only one reader at a time, so each camera has its own reservation."""
    return f"camera-{name}.lock"


@contextmanager
def reserve(state: Path, what: str = ARMS, wait: float | None = None) -> Iterator[bool]:
    """True if it is ours until the end of the block. If it is in use, it waits a moment first."""
    state.mkdir(exist_ok=True)
    wait = WAIT if wait is None else wait
    deadline = time.monotonic() + wait
    with open(state / what, "w") as file, open(_queue(state, what), "w") as queue:  # closing, or a crash, ends the reservation
        if wait:
            fcntl.flock(queue, fcntl.LOCK_SH)
        while not (ours := _try(file)) and time.monotonic() < deadline:
            time.sleep(0.1)
        fcntl.flock(queue, fcntl.LOCK_UN)
        yield ours


def someone_waits(state: Path, what: str) -> bool:
    """Does a command wait for what we have reserved? The app then lets go, because a command comes first."""
    with open(_queue(state, what), "w") as queue:
        return not _try(queue)


def _queue(state: Path, what: str) -> Path:
    return state / f"{what}.queue"


def _try(file) -> bool:
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True
