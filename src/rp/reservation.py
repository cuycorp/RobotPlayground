"""Reservation module: only one rp command at a time talks to the motors, also from another container."""
from __future__ import annotations

import fcntl
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

FILE = "arms.lock"
WAIT = 5  # seconds; a check of one arm takes less


@contextmanager
def reserve(state: Path) -> Iterator[bool]:
    """True if the arms are ours until the end of the block. If they are in use, it waits a moment first."""
    state.mkdir(exist_ok=True)
    deadline = time.monotonic() + WAIT
    with open(state / FILE, "w") as file:  # closing it, or a crash, ends the reservation
        while not (ours := _try(file)) and time.monotonic() < deadline:
            time.sleep(0.1)
        yield ours


def _try(file) -> bool:
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True
