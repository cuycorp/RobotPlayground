"""Registry module: which adapters are plugged in, and which arm is each one? It never opens a port."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pyudev

from rp.profile import Profile, Role

ADAPTER_USB_ID = "1a86:55d3"  # the board on an SO-100 arm; phones and other serial devices have another id
BY_ID = Path("/dev/serial/by-id")


@dataclass(frozen=True)
class SerialDevice:
    usb_id: str
    serial: str       # belongs to the board, so it never changes
    port: str | None  # stable path, looked up at every call; None if Linux made none
    tty: str          # follows the plug order: only evidence, never saved
    driver: str = "unknown driver"  # the part of Linux that made the port
    plug_in: int = 0  # Linux gives a new number at every plug-in, also when the port stays the same


class AssignmentRefused(Exception):
    """Nothing was saved. Says what is wrong and what to do next."""

    def __init__(self, problem: str, next_step: str) -> None:
        super().__init__(problem)
        self.problem, self.next_step = problem, next_step


@dataclass(frozen=True)
class LocatedArm:
    role: Role
    usb_serial: str | None         # saved in the profile
    adapter: SerialDevice | None   # where it is now; None if not plugged in


def serial_devices() -> list[SerialDevice]:
    """Every USB serial device with a serial number, phones included."""
    stable = {str(link.resolve()): str(link) for link in BY_ID.iterdir()} if BY_ID.exists() else {}
    found = []
    for tty in pyudev.Context().list_devices(subsystem="tty"):
        usb = tty.find_parent("usb", "usb_device")
        # The container has no udev database, so ID_SERIAL is missing: read the USB device itself.
        if usb is None or not usb.attributes.get("serial"):
            continue
        vendor, product, serial = (usb.attributes.asstring(a) for a in ("idVendor", "idProduct", "serial"))
        interface = tty.find_parent("usb", "usb_interface")
        found.append(SerialDevice(f"{vendor}:{product}", serial, stable.get(tty.device_node), tty.device_node,
                                  interface.driver if interface and interface.driver else "unknown driver",
                                  usb.attributes.asint("devnum")))
    return found


def adapters_on_usb() -> list[str]:
    """Serial numbers of the adapters Linux sees on USB, even if no driver made a port for them."""
    found = []
    for usb in pyudev.Context().list_devices(subsystem="usb", DEVTYPE="usb_device"):
        read = {a: usb.attributes.get(a, b"").decode(errors="replace") for a in ("idVendor", "idProduct", "serial")}
        if f"{read['idVendor']}:{read['idProduct']}" == ADAPTER_USB_ID:
            found.append(read["serial"])
    return found


def adapters() -> list[SerialDevice]:
    """The adapters plugged in now, and nothing else."""
    return [d for d in serial_devices() if d.usb_id == ADAPTER_USB_ID]


def locate(robot: Profile, plugged: list[SerialDevice]) -> dict[Role, LocatedArm]:
    """Where is the leader, and where is the follower?"""
    by_serial = {a.serial: a for a in plugged}
    saved = {role: robot.arms.of(role).usb_serial for role in Role}
    return {role: LocatedArm(role, serial, by_serial.get(serial)) for role, serial in saved.items()}


def without_role(robot: Profile, plugged: list[SerialDevice]) -> list[SerialDevice]:
    taken = {robot.arms.of(role).usb_serial for role in Role}
    return [a for a in plugged if a.serial not in taken]


def choose_adapter(role: Role, robot: Profile, plugged: list[SerialDevice]) -> SerialDevice:
    """The one plugged-in adapter without a role. The user connects one new arm at a time; we never guess."""
    current = robot.arms.of(role).usb_serial
    free = without_role(robot, plugged)
    if current:
        raise AssignmentRefused(f"The {role} already has the adapter with serial number {current}",
                                f"To change it, set the usb_serial of the {role} to null in the profile, then assign again")
    if len(free) > 1:
        raise AssignmentRefused("More than one adapter without a role", "Unplug one arm, then assign again")
    if not free:
        taken = [arm.role for arm in locate(robot, plugged).values() if arm.adapter]
        seen = f"Only the {' and the '.join(taken)} is plugged in" if taken else "No adapter is plugged in"
        raise AssignmentRefused(seen, f"Plug in the {role}; if it is already plugged in, try another cable")
    return free[0]
