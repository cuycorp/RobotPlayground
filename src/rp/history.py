"""History module: every check of an arm or a camera is kept, so results can be compared."""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from rp.checks import Check

FILE = "history.db"


@dataclass(frozen=True)
class Entry:
    id: int
    at: str  # UTC
    part: str  # leader, follower, or the name of a camera
    links: list[Check]


def save(state: Path, part: str, links: list[Check]) -> Entry:
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _open(state) as db:
        row = db.execute("INSERT INTO checks (at, role, links) VALUES (?, ?, ?)", (at, str(part), json.dumps([asdict(c) for c in links])))
        return Entry(row.lastrowid, at, str(part), links)


def latest(state: Path, count: int, part: str | None = None) -> list[Entry]:
    """Newest first. Everything, or only one arm or camera."""
    with _open(state) as db:
        rows = db.execute("SELECT id, at, role, links FROM checks WHERE role = ? OR ? IS NULL ORDER BY id DESC LIMIT ?",
                          (part, part, count)).fetchall()
    return [Entry(number, at, name, [Check(**c) for c in json.loads(links)]) for number, at, name, links in rows]


@contextmanager
def _open(state: Path) -> Iterator[sqlite3.Connection]:
    state.mkdir(exist_ok=True)
    with closing(sqlite3.connect(state / FILE)) as db, db:  # the inner one saves the changes
        db.execute("CREATE TABLE IF NOT EXISTS checks (id INTEGER PRIMARY KEY, at TEXT, role TEXT, links TEXT)")
        yield db
