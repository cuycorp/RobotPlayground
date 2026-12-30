"""Every check returns a colour, a word, the evidence and, if needed, the next step."""
from __future__ import annotations

import errno
import importlib.metadata
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from rp import budget
from rp.calibration import Ruler
from rp.cameras import Failed, Look, Reason
from rp.motors import Answer
from rp.profile import Camera, Profile, Role
from rp.registry import ADAPTER_USB_ID, LocatedArm, SerialDevice

if TYPE_CHECKING:
    from rp.recording import Episode

# The supplies are 5 V, and both arms reported 5.6 to 5.7 V at rest (2026-12-22). These limits leave a margin
# around that. They are our choice, not limits from the motor's maker.
LOWEST_VOLTS, HIGHEST_VOLTS = 4.5, 6.0
# Mean brightness, 0 to 255. A dark room is above this; a covered lens or a locked phone is below.
BLACK = 8
LONGEST_WAIT = 0.2  # seconds without a new picture
MOST_REPEATED = 0.25  # part of the frames that may show an old picture. At 25 pictures per second it is about 0.17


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
    """The text of one arm or camera, line by line: the same in the terminal and in the Doctor log."""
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
    return first_problem(links) or Check("Doctor", "green", "Passed", f"all {len(links)} checks")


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


def calibration_file(role: Role, own: Ruler | None, file: Path, damage: str = "") -> Check:
    """Is there a file to read the joint limits from? It does not ask the motors."""
    if own is None:
        return Check("Calibration file", "yellow", "Calibrate now", damage or f"there is no file {file}", f"make calibrate ROLE={role}")
    return Check("Calibration file", "green", "Found", f"read from {file}")


def joint_limit(joint: str, model: tuple[float, float], measured: int | None, full_turn: bool, role: Role) -> Check:
    """How far one joint turned during the calibration, beside the two ends in the 3D model. All in degrees."""
    total = round(model[1] - model[0])
    in_model = f"3D model: {total}°, from {model[0]:g}° to {model[1]:g}°"
    if full_turn:
        return Check(joint, "grey", "Not measured", f"{in_model}. LeRobot saves a full turn for this joint. That is normal; the cable is what limits it")
    if measured is None:
        return Check(joint, "grey", "Not measured", f"{in_model}. There is no measurement in the calibration file")
    evidence = f"Calibration: {measured}°. {in_model}"
    if too_small(measured, total):
        return Check(joint, "yellow", "Turns too little", evidence,
                     f"With the power off, can you move it to both ends by hand? Then make calibrate ROLE={role}, but not in the middle of a dataset", f"{measured}°")
    return Check(joint, "green", "Measured", evidence, value=f"{measured}°")


def too_small(measured: int, model: int) -> bool:
    """Did this joint turn so little that the calibration may have missed an end of the joint?"""
    # YOUR DECISION (slice 12). Now: less than 80% of the 3D model. The base of the leader is the closest one:
    # 182 of 220 degrees is 83%. A limit of 85% would make it yellow.
    # Another choice: compare with the same joint of the other arm, because both are the same type.
    return measured < 0.8 * model


def camera(links: list[Check]) -> Check:
    """One verdict for the whole camera."""
    if problem := first_problem(links):
        return problem
    return Check("Camera", "green", "Live", links[-1].evidence, value=f"{links[-2].value} · {links[-1].value}")


def camera_not_installed() -> Check:
    return Check("Camera", "grey", "Not installed", "optional: its place in the profile is empty")


def camera_opening() -> Check:
    return Check("Camera", "grey", "Checking", "the first pictures are measured now")


def camera_reserved() -> Check:
    return Check("Picture", "red", "In use", "not opened: another rp command reads this camera, and only one can",
                 "Wait until it ends, or stop it with Ctrl-C. Then check again")


def phone(answer: str) -> Check:
    """`answer`: the word of adb about the phone, from scripts/phone_state.sh."""
    evidence = f"adb devices: {answer}"
    if answer == "device":
        return Check("Phone", "green", "Connected", f"{evidence} (the phone allows this laptop)")
    if answer == "unauthorized":
        return Check("Phone", "yellow", "Allow on phone", evidence, "Unlock the phone and accept the message about USB debugging")
    if answer == "several":
        return Check("Phone", "yellow", "Choose one phone", f"{evidence} phones",
                     "Unplug the others, or put the serial number of yours in .env as ANDROID_SERIAL")
    if answer == "missing":
        return Check("Phone", "red", "Not connected", evidence,
                     "Plug in the USB cable of the phone. If it is in, switch on USB debugging in its Developer options")
    if answer == "no permissions":
        return Check("Phone", "red", "Not allowed", evidence,
                     "Linux does not let you use the phone. Run: sudo apt install android-sdk-platform-tools-common. Then plug the phone in again")
    return Check("Phone", "red", "Does not answer", evidence, "Unplug the USB cable of the phone, plug it in again and unlock the phone")


def camera_device(camera: Camera, error: int | None) -> Check:
    name = "Camera device"
    if error is None:
        return Check(name, "green", "Found", f"open {camera.device}: allowed")
    evidence = f"open {camera.device}: {os.strerror(error)}"
    if error == errno.ENOENT:
        step = "Start the virtual camera: make camera" if camera.source == "phone" else "Plug in the camera, or correct its device in the profile"
        return Check(name, "red", "Missing", evidence, step)
    if error in (errno.EACCES, errno.EPERM):
        return Check(name, "red", "Not allowed", evidence, 'Check group_add "44" and the 81 line in device_cgroup_rules in compose.yaml')
    return Check(name, "red", "Does not open", evidence, "Close other programs that use the camera, then check again")


def connection(answer: str) -> Check | None:
    """`answer`: the line of scripts/phone_camera.sh about the button Connect. None if it says nothing about a problem."""
    word, _, detail = answer.partition(" ")
    if word == "connecting":
        return Check("Picture", "grey", "Connecting", "droidcam-cli connects to the phone now")
    if word == "driver":
        return Check("Camera device", "yellow", "Start the driver", "/dev/video20 is missing", "Once, in the terminal: make camera-driver. Then press Connect")
    if word == "failed":
        return Check("Picture", "red", "Does not connect", f"droidcam-cli: {detail or 'no picture came'}",
                     "Open DroidCam on the phone, then press Connect. If its address is new, in the terminal: make camera IP=<address in DroidCam>")
    return None


NO_PICTURE = {
    Reason.silent: "no program puts pictures into the camera",
    Reason.busy: "another program reads it",
    Reason.settings: "it does not accept the size or speed of the profile",
    Reason.stopped: "the pictures stopped",
}


def no_picture(camera: Camera, problem: Failed) -> Check:
    evidence = f"{NO_PICTURE[problem.reason]}: {problem}"
    if problem.reason is Reason.busy:
        return Check("Picture", "red", "In use", evidence, "Close the other program that reads this camera, for example a browser or a video call")
    if problem.reason is Reason.settings:
        return Check("Picture", "red", "Other settings", evidence,
                     f"The profile asks for {camera.width} x {camera.height} at {camera.fps} per second. "
                     + ("The phone gives 640 x 480 at 30: put that in the profile, then restart make camera" if camera.source == "phone" else "Change the profile to what the camera can do"))
    step = "Open DroidCam on the phone. Then press Connect in the app, or in the terminal: make camera" if camera.source == "phone" else "Unplug the camera and plug it in again"
    return Check("Picture", "red", "No picture", evidence, step)


def picture(camera: Camera, look: Look) -> Check:
    size = f"{look.width} x {look.height}"
    evidence = f"read {camera.device}: {size}, brightness {look.brightness:.0f} of 255"
    if look.brightness < BLACK:
        step = "Open DroidCam and keep the screen of the phone awake" if camera.source == "phone" else "Take the cover off the lens"
        return Check("Picture", "yellow", "Black picture", evidence, step + ". Is the light on?", size)
    if look.frozen:
        step = "Unlock the phone and open DroidCam. If that does not help, restart make camera" if camera.source == "phone" else "Unplug the camera and plug it in again"
        return Check("Picture", "yellow", "Frozen picture", f"{evidence}, but it never changes", step, size)
    return Check("Picture", "green", "Arrives", evidence, value=size)


def speed(camera: Camera, look: Look) -> Check:
    evidence = f"{look.per_second:.1f} pictures per second (wanted: {camera.fps}), longest wait {look.longest_wait * 1000:.0f} ms"
    value = f"{look.per_second:.0f} per second"
    if steady(look, camera.fps):
        return Check("Speed", "green", "Steady", evidence, value=value)
    step = "Put the phone and the laptop closer together, close other apps on the phone and let it cool down. More light also helps" if camera.source == "phone" else "Use another USB port, and more light"
    return Check("Speed", "yellow", "Not steady", evidence, step, value)


def steady(look: Look, wanted: int) -> bool:
    """Is this picture good enough to record a demonstration?"""
    # YOUR DECISION (slice 5). Now: at most 10% too slow, and never more than 200 ms without a picture.
    # Stricter: cleaner recordings, but the check is yellow more often. Looser: the arm may move 200 ms without being seen.
    return look.per_second >= 0.9 * wanted and look.longest_wait <= LONGEST_WAIT


# Sessions

FREE_GB = 5  # 50 demonstrations need well below 1 GB; a full disk would damage the dataset
LAGGING = 5  # percent of the joint's range


def disk(folder: Path) -> Check:
    """`folder`: where the datasets are. It may not exist yet."""
    while not folder.exists():
        folder = folder.parent
    free = shutil.disk_usage(folder).free / 1e9
    evidence = f"{free:.0f} GB free, {FREE_GB} GB needed"
    if free < FREE_GB:
        return Check("Disk", "red", "Full", evidence, "Delete files that you do not need. docker system df shows what Docker uses")
    return Check("Disk", "green", "Enough", evidence, value=f"{free:.0f} GB free")


def joint(name: str, gap: float) -> Check:
    evidence = f"{gap:.0f}% of its range between leader and follower"
    if gap > LAGGING:
        return Check(name, "red", "Lagging", evidence, value=f"{gap:.0f}%")
    return Check(name, "green", "Follows", evidence, value=f"{gap:.0f}%")


def episode(e: Episode) -> Check:
    """Is this demonstration complete? It is saved in any case."""
    evidence = (f"{e.frames} frames, {e.per_second:.1f} per second. The camera had no new picture in {e.repeated} of them, "
                f"longest wait {e.longest_wait * 1000:.0f} ms")
    value = f"{e.seconds:.1f} s"
    if e.per_second < 0.95 * e.fps or e.longest_wait > LONGEST_WAIT or e.repeated > MOST_REPEATED * e.frames:
        return Check(f"Episode {e.number}", "yellow", "Look at it", evidence, "Pictures are missing. Replay it; if it looks wrong, record one more", value)
    return Check(f"Episode {e.number}", "green", "Complete", evidence, value=value)


def recorded(saved: list[Episode], wanted: int, dataset: str) -> Check:
    evidence = f"{len(saved)} of {wanted} demonstrations saved in {dataset}"
    if not saved:
        return Check("Recording", "grey", "Nothing saved", "you stopped before the first demonstration was finished", "Start again when you are ready")
    if len(saved) < wanted:
        return Check("Recording", "green", "Stopped", evidence, "Record again to add more. Or replay one")
    return Check("Recording", "green", "Finished", evidence, "Replay one, with the cube in the same place as in that demonstration")


def interrupted(name: str, error: object, saved: int = 0) -> Check:
    kept = f" The {saved} demonstrations before it are saved." if saved else ""
    return Check(name, "red", "Connection lost", f"{error}.{kept}",
                 "If an arm still holds its pose, support it and switch off its power. Then: make doctor")


def too_slow(error: object, saved: int) -> Check:
    return Check("Recording", "red", "Laptop too slow", f"{error}. {saved} demonstrations of this session are saved", "Close other programs, above all browser windows. Then record again")


def replayed(number: int, steps: int, of: int, worst: dict[str, float]) -> Check:
    if steps < of:
        return Check("Replay", "green", "Stopped", f"{steps} of {of} steps of episode {number}")
    motor, most = max(worst.items(), key=lambda item: item[1])
    unit = "%" if motor.startswith("gripper") else " degrees"
    return Check("Replay", "green", "Finished", f"all {of} steps of episode {number}. Largest distance to the recorded pose: {most:.1f}{unit} at {motor.removesuffix('.pos')}",
                 "Did the cube move as in the recording? If not, the cube or the base of the arm is in another place: mark both with tape")


def moved(steps: int, seconds: float, limited: int, limit: float) -> Check:
    return Check("Teleoperation", "green", "Stopped", f"{steps} steps in {seconds:.1f} seconds ({steps / seconds:.0f} per second), {limited} of them limited to {limit:g} degrees")


def no_step_limit(file: str) -> Check:
    return Check("Step limit", "yellow", "Choose a step limit", "max_step_degrees of the follower is empty", f"Set max_step_degrees of the follower in {file}")


def no_camera(file: str) -> Check:
    return Check("Camera", "yellow", "Add a camera", "every camera in the profile is empty, and the policy learns from pictures", f"Fill in the exterior camera in {file}")


def dataset_damaged(found: object) -> Check:
    return Check("Dataset", "red", "Damaged", str(found), "A recording was cut off. Rename this folder, then record again. Your other datasets are not touched")


def dataset_differs(dataset: str, difference: str) -> Check:
    return Check("Dataset", "red", "Other settings", f"{dataset}: {difference}",
                 "New and old demonstrations would not fit together. Undo the change in the profile, or choose another dataset name there")


def no_episode(number: int, count: int) -> Check:
    if not count:
        return Check("Episode", "yellow", "Record first", "no demonstration is recorded yet", "make record")
    return Check("Episode", "red", "Not found", f"episode {number} does not exist", f"Choose a number from 1 to {count}")


def broke_off(last_lines: str) -> Check:
    return Check("Session", "red", "Did not start", last_lines or "it gave no reason", "Run the command in the terminal to see everything it says")


def _seen(adapter: SerialDevice) -> str:
    return f"serial number {adapter.serial}, now {adapter.tty}, USB id {adapter.usb_id}"
