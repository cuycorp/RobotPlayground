"""Every check returns a colour, a word, the evidence and, if needed, the next step."""
from __future__ import annotations

import importlib.metadata
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rp import budget
from rp.profile import Role
from rp.registry import LocatedArm, SerialDevice


@dataclass(frozen=True)
class Check:
    name: str
    colour: str  # green = ready, red = failed, yellow = needs a step from you, grey = not checked yet
    word: str
    evidence: str
    next_step: str = ""


def lerobot() -> Check:
    want = "0.7.0"
    try:
        have = importlib.metadata.version("lerobot")
    except importlib.metadata.PackageNotFoundError:
        return Check("LeRobot", "red", "Not installed", "no lerobot package in this container", "docker compose build app")
    if have != want:
        return Check("LeRobot", "red", "Wrong version", f"found {have}, expected {want}", "Set LEROBOT_VERSION in .env, then rebuild")
    return Check("LeRobot", "green", "Ready", f"version {have}")


def hugging_face() -> Check:
    from huggingface_hub import HfApi, get_token
    from huggingface_hub.errors import HfHubHTTPError

    token = get_token()
    if not token:
        return Check("Hugging Face", "yellow", "Add token", "no token found", "Put HF_TOKEN in .env (needed from slice 7)")
    source = "from .env" if os.environ.get("HF_TOKEN") else "from your earlier login on this laptop"
    try:
        who = HfApi().whoami(token=token)
    except HfHubHTTPError as e:
        return Check("Hugging Face", "red", "Token refused", f"token {source}: HTTP {e.response.status_code}", "Create a new write token")
    except Exception as e:  # no network, DNS, timeout
        return Check("Hugging Face", "red", "Cannot be reached", type(e).__name__, "Check the internet connection")
    return Check("Hugging Face", "green", "Connected", f"user {who['name']}, token {source}")


def gpu_prices(state: Path) -> Check:
    gpu = budget.load(state, budget.GPU_FILE)
    if not gpu:
        return Check("GPU prices", "yellow", "Read them once", "state/gpu.json does not exist", "docker compose run --rm gpu")
    return Check("GPU prices", "green", "Known",
                 f"{gpu['gpu']} at {gpu['provider']}: ${gpu['usd_per_hour']:.2f}/h before tax, read {gpu['checked_at'][:10]}")


def gpu_key(state: Path) -> Check:
    gpu = budget.load(state, budget.GPU_FILE)
    if not gpu or not gpu["keys_known"]:
        return Check("GPU key", "yellow", "Not checked", "no information from the gpu container", "docker compose run --rm gpu")
    if gpu["keys_missing"]:
        return Check("GPU key", "yellow", "Add key file", "missing: " + ", ".join(gpu["keys_missing"]), "Needed from slice 8")
    return Check("GPU key", "green", "Present", "files found; the login itself is tested in slice 8")


def credits(state: Path, tax: float, today: date) -> Check:
    gpu, saved = budget.load(state, budget.GPU_FILE), budget.load(state, budget.BALANCE_FILE)
    if not gpu:
        return Check("Credits", "yellow", "Waiting for prices", "cannot compare without a price", "docker compose run --rm gpu")
    low, high = budget.total(gpu["usd_per_hour"], tax)
    usd = saved and saved["usd"]
    colour, word = budget.credit_state(usd, saved and date.fromisoformat(saved["typed_on"]), low, high, today)
    if usd is None:
        return Check("Credits", colour, word, "no balance typed yet", "rp balance <dollars>, from the billing page of your GPU provider")
    return Check("Credits", colour, word, f"${usd:.2f}, typed on {saved['typed_on']}; the task needs ${low:.2f} to ${high:.2f}",
                 "" if colour == "green" else "rp balance <dollars>, or lower the number of runs")


def run_limit(state: Path, tax: float, limit: float | None) -> Check:
    gpu = budget.load(state, budget.GPU_FILE)
    longest = budget.cost(budget.TRAINING_RUN, gpu["usd_per_hour"], tax)[1] if gpu else None
    reach = f"the longest run costs ${longest:.2f}" if longest else "price not known yet"
    if limit is None:
        return Check("Limit per run", "yellow", "Choose a limit", reach, "Set budget.max_run_usd in the profile")
    if longest and limit < longest:
        return Check("Limit per run", "yellow", "Below the longest run", f"limit ${limit:.2f}; {reach}", "Raise the limit, or accept shorter runs")
    return Check("Limit per run", "green", "Set", f"limit ${limit:.2f}; {reach}")


def board(arm: LocatedArm) -> Check:
    if not arm.usb_serial:
        return Check("Board", "yellow", "Assign a role", "no adapter saved for this arm",
                     f"Plug in this arm, then: make assign ROLE={arm.role}")
    if not arm.adapter:
        return Check("Board", "red", "Not found", f"serial number {arm.usb_serial} is not plugged in",
                     "Try another cable, then another port")
    if not arm.adapter.port:
        return Check("Board", "red", "No stable port", f"{_seen(arm.adapter)}, but nothing in /dev/serial/by-id",
                     "Unplug the USB cable, plug it in again and wait two seconds")
    return Check("Board", "green", "Found", _seen(arm.adapter))


def board_without_role(adapter: SerialDevice, free_roles: list[Role]) -> Check:
    if free_roles:
        step = " or ".join(f"make assign ROLE={role}" for role in free_roles)
    else:
        step = "Both roles are taken. To use this one, set a usb_serial to null in the profile"
    return Check("Board", "yellow", "Assign a role", _seen(adapter), step)


def motors() -> Check:
    return Check("Motors", "grey", "Not checked yet", "this check comes with slice 2")


def calibration() -> Check:
    return Check("Calibration", "grey", "Not checked yet", "this check comes with slice 3")


def _seen(adapter: SerialDevice) -> str:
    return f"serial number {adapter.serial}, now {adapter.tty}, USB id {adapter.usb_id}"
