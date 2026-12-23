"""Every check returns a colour, a word, the evidence and, if needed, the next step."""
from __future__ import annotations

import importlib.metadata
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rp import budget
from rp.calibration import Ruler
from rp.motors import Answer
from rp.profile import Profile, Role
from rp.registry import ADAPTER_USB_ID, LocatedArm, SerialDevice


# The supplies are 5 V, and both arms reported 5.6 to 5.7 V at rest (2026-12-22). These limits leave a margin
# around that. They are our choice, not limits from the motor's maker.
LOWEST_VOLTS, HIGHEST_VOLTS = 4.5, 6.0


ICON = {"green": "✔", "yellow": "✋", "red": "✘", "grey": "○"}


@dataclass(frozen=True)
class Check:
    name: str
    colour: str  # green = ready, red = failed, yellow = needs a step from you, grey = not checked yet
    word: str
    evidence: str
    next_step: str = ""
    value: str = ""  # the measured value in a few characters, for a screen


def state(check: Check) -> str:
    return f"{ICON[check.colour]} {check.word}"


def report(title: str, layers: list[Check], strong: Callable[[str], str] = str, faint: Callable[[str], str] = str,
           state: Callable[[Check], str] = state) -> str:
    """The text of one arm, line by line: the same in the terminal and in the Doctor log."""
    lines = [strong(title)]
    width = max(12, *(len(c.name) for c in layers))
    for c in layers:
        lines.append(f"  {c.name:<{width}} {state(c)}  {faint(c.evidence)}")
        if c.next_step:
            lines.append(f"  {'':<{width}} Next step: {c.next_step}")
    return "\n".join(lines)


def overview(robot: Profile, state: Path, tax: float, today: date) -> list[Check]:
    """Everything that does not need the arms."""
    return [lerobot(), hugging_face(), gpu_prices(state), gpu_key(state),
            credits(state, tax, today), run_limit(state, tax, robot.budget.max_run_usd)]


def arm(board: Check, links: list[Check] | None, checking: bool) -> Check:
    """One verdict for the whole arm. `links`: the last result of the doctor, None if this plug-in was not checked."""
    if board.colour != "green":
        return board
    if checking:
        return Check("Arm", "grey", "Checking", "the doctor asks the motors now")
    if links is None:
        return Check("Arm", "grey", "Not checked yet", "the motors and the calibration were not checked since it was plugged in")
    return first_problem(links) or Check("Arm", "green", "Ready", "board, motors and calibration are all green")


def first_problem(links: list[Check]) -> Check | None:
    return next((c for c in links if c.colour != "green"), None)


def result(links: list[Check]) -> Check:
    """One line for a check in the history."""
    return first_problem(links) or Check("Arm", "green", "Passed", f"all {len(links)} checks")


def not_checked(name: str) -> Check:
    return Check(name, "grey", "Not checked yet", "")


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


def not_an_arm(device: SerialDevice) -> Check:
    return Check("Board", "grey", "Ignored", f"USB id {device.usb_id}, now {device.tty}; the board of an arm has {ADAPTER_USB_ID}")


def motors_not_checked() -> Check:
    return Check("Motors", "grey", "Not checked yet", "make doctor asks them")


def motors(answers: list[Answer]) -> Check:
    """Turn "which motors answered, and with how many volts" into one clear message.

    `answers` always has six items, motor 1 first. `volts` is None if that motor did not answer.
    """
    name = "Motors and power"
    evidence = "read Present_Voltage: " + ", ".join(f"{a.id} {a.name} " + (f"{a.volts:.1f} V" if a.volts is not None else "no answer") for a in answers)
    missing = [a for a in answers if a.volts is None]
    if len(missing) == len(answers):
        return Check(name, "yellow", "Switch on power", evidence,
                     "Switch on the power supply of this arm. If it is on, check the cable to motor 1")
    if missing:
        first = missing[0]
        step = f"Switch the power off, then reseat the cable to motor {first.id} ({first.name})"
        if any(a.volts is not None and a.id > first.id for a in answers):  # the cable works: later motors use it too
            step = f"The motors after it do answer, so look at motor {first.id} ({first.name}) itself: its plugs and its motor number"
        return Check(name, "red", "Motor missing", evidence, step)
    # The motor with the worst voltage decides: an average would hide one bad cable.
    volts = [a.volts for a in answers]
    span = f"{min(volts):.1f} V" if min(volts) == max(volts) else f"{min(volts):.1f} to {max(volts):.1f} V"
    if min(volts) < LOWEST_VOLTS or max(volts) > HIGHEST_VOLTS:
        return Check(name, "yellow", "Check the voltage", evidence,
                     f"Expected {LOWEST_VOLTS} to {HIGHEST_VOLTS} V. Check the power supply and the motor cables", span)
    return Check(name, "green", "6 of 6 answer", evidence, value=span)


def calibration_not_checked() -> Check:
    return Check("Calibration", "grey", "Not checked yet", "make doctor compares it")


def calibration(role: Role, held: Ruler, own: Ruler | None, other: Ruler | None, file: Path) -> Check:
    """Do the motors hold the numbers of this arm's file, or those of the other arm?"""
    step = f"make calibrate ROLE={role}"
    # The other arm comes first: if both files are the same, one of them is wrong and nothing may move.
    if held == other:
        return Check("Calibration", "red", "Belongs to the other arm", f"the motors hold the numbers of the {role.other}'s file",
                     "Check the motor cables, then the roles (make devices). If LeRobot offers a calibration file, do not press ENTER")
    if own is None:
        return Check("Calibration", "yellow", "Calibrate now", f"there is no file {file}", step)
    if held != own:
        different = [name for name in held if held[name] != own.get(name)]
        return Check("Calibration", "yellow", "Calibrate now",
                     f"the motors and the file have different numbers for: {', '.join(different)}", step)
    return Check("Calibration", "green", "Matches", f"the motors hold the same numbers as {file}")


def _seen(adapter: SerialDevice) -> str:
    return f"serial number {adapter.serial}, now {adapter.tty}, USB id {adapter.usb_id}"
