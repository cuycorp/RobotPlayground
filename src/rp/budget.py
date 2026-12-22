"""Budget module: what do I have, what will the task cost, what is left?"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

BALANCE_FILE, GPU_FILE = "balance.json", "gpu.json"
MAX_AGE = timedelta(days=30)


@dataclass(frozen=True)
class Step:
    name: str
    low_hours: float
    high_hours: float


# First guess. The speed test in slice 8 replaces the training hours with a measurement.
TRAINING_RUN = Step("One training run", 2, 6)
RUNS = 3
CUBE_TASK = [
    Step("Speed test", 0.25, 0.25),
    Step(f"Training, {RUNS} runs", RUNS * TRAINING_RUN.low_hours, RUNS * TRAINING_RUN.high_hours),
    Step("Policy on a remote GPU (only if needed)", 1, 1),
]


def cost(step: Step, usd_per_hour: float, tax_percent: float) -> tuple[float, float]:
    rate = usd_per_hour * (1 + tax_percent / 100)
    return step.low_hours * rate, step.high_hours * rate


def total(usd_per_hour: float, tax_percent: float, steps=CUBE_TASK) -> tuple[float, float]:
    costs = [cost(s, usd_per_hour, tax_percent) for s in steps]
    return sum(c[0] for c in costs), sum(c[1] for c in costs)


def credit_state(balance: float | None, typed_on: date | None, low: float, high: float, today: date) -> tuple[str, str]:
    """Colour and word for the credits, as defined in section 5 of the project definition."""
    if balance is None:
        return "yellow", "Enter your balance"
    if today - typed_on > MAX_AGE:
        return "yellow", "Balance is old, type it again"
    if balance >= high:
        return "green", "Credits are enough"
    if balance >= low:
        return "yellow", "Might run out"
    return "red", "Not enough"


def load(folder: Path, name: str) -> dict | None:
    path = folder / name
    return json.loads(path.read_text()) if path.exists() else None


def save_balance(folder: Path, usd: float, today: date) -> None:
    (folder / BALANCE_FILE).write_text(json.dumps({"usd": usd, "typed_on": today.isoformat()}))
