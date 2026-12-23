---
name: so-arm-connect
description: Connecting, diagnosing or reconnecting the SO-100 arms and cameras on this laptop. Use when an arm or camera is "not detected", a port is wrong or busy, calibration is missing, or before any teleop/record session.
---

# SO-100 connection

Walk the **connection chain** in order and stop at the first link that fails. Each link has a check and a fix; report the evidence (command + output) for every link you test, because the user's core complaint is tools that hide where things break.

## Known hardware (verified 2026-11-29)

| Thing | Value |
|---|---|
| Arm adapters | 2x WCH CH343, USB id `1a86:55d3`, driver `cdc_acm` -> `/dev/ttyACM*` |
| Adapter serials | leader `5876042951`, follower `5B14033769` (assigned 2026-12-22, saved in `profiles/so100-fc.yaml`; check with `make devices`) |
| Stable path | `/dev/serial/by-id/usb-1a86_USB_Single_Serial_<serial>-if00` |
| Calibration | id `so100-fc` for both arms: `~/.cache/huggingface/lerobot/calibration/robots/so_follower/so100-fc.json`, `.../teleoperators/so_leader/so100-fc.json`. Both recorded 2026-12-22 with `make calibrate`. Do not use the older `magnus_*.json` files: the motors no longer hold those numbers |
| LeRobot | 0.7.0 in the project container (target); conda env `lerobot` holds an unreleased 0.5.2 snapshot, usable until the container exists |
| Exterior camera | The user's Android phone: DroidCam over Wi-Fi or USB into `v4l2loopback`, always `/dev/video20`. Tested 2026-12-23 over the phone's hotspot: 25 to 30 pictures per second (the cable is not tested yet). The picture continues when the phone is locked or DroidCam is swiped away; only Stop in DroidCam ends it. Start with `make camera`, check with `make doctor CAMERA=exterior`. Never print or commit the phone's serial; it stays in `.env` as `ANDROID_SERIAL`, needed only with several phones |
| Spare camera | Integrated webcam `0c45:671b`, use `fourcc=MJPG` (all USB devices share one USB 2.0 bus) |
| Wrist camera | None yet. Report it as "not installed", never as a failure |

## The chain

1. **USB** — `lsusb | grep 1a86:55d3` shows one line per plugged arm. Missing: cable, power, or a dead port.
2. **Driver** — `journalctl -k -n 50 | grep -E "ttyACM|cdc_acm"` shows the bind. brltty is inactive on this machine; only revisit it if `ttyUSB` devices vanish.
3. **Permission** — user is in `dialout`; `ls -l /dev/ttyACM*` must show group `dialout`.
4. **Name** — always pass the `/dev/serial/by-id/...` path. `ttyACM<n>` numbers follow plug order and go stale.
5. **Port busy** — `fuser /dev/ttyACM*` must be empty. LeLab, phosphobot, or a crashed lerobot process can hold it.
6. **Motors** — the bus answers on all 6 IDs (1-6) at 1 Mbps; a partial answer means a loose daisy-chain cable or low supply voltage.
7. **Calibration** — `make doctor` compares the motors with the file `<calibration root>/<robot name>/<id>.json`; fix with `make calibrate ROLE=<role>`. A match does not prove that every joint reached both ends: 0 degrees is halfway between them, so a missed end gives a constant offset. Compare the ranges of both arms. Robot name is `so_follower` / `so_leader` for both SO-100 and SO-101 types; pass `--robot.id=so100-fc`, `--teleop.id=so100-fc`.
8. **Version** — run lerobot from the project container. Inside it, "Operation not permitted" on a device means a missing `device_cgroup_rules` entry (166 serial, 81 video).

Done when every link reports pass with its evidence, or the first failing link is named with its fix.

## LeLab

Not used by this project. Close it before a session, since it can hold the port. Its saved port files (`~/.cache/huggingface/lerobot/ports/`) contain old `ttyACM` names. SO-100 vs SO-101 naming is not a fault: LeRobot registers both on the same class. An Android phone also shows up as `/dev/ttyACM*`; accept only USB id `1a86:55d3`.

## Phone camera

```bash
make camera IP=<address>        # Wi-Fi, address from the DroidCam screen; fails on a guest Wi-Fi, which keeps devices apart; remembered. IP=usb for the cable
make camera                     # the same way as last time; keep it open; the user runs it, because it can ask for the password
make doctor CAMERA=exterior     # in a second terminal
```
The doctor walks four links: Phone (adb, only with the cable), Camera device (`/dev/video20`), Picture, Speed. `scripts/phone_camera.sh` holds the `modprobe` and `droidcam-cli` commands. Only one program can read `/dev/video20` at a time: "In use" means a browser, a video call or another rp command. Plan B is scrcpy 5.x from its website (Ubuntu's version is too old for camera use).

The button Connect on the Devices screen does the same while `make app` runs. `make camera-driver`, once, starts `/dev/video20` at every start of the laptop.

## Teleop check command

```bash
make teleop SECONDS=10
```
The user runs it, with a hand at the power switch: it moves the follower, which drops at the end.
