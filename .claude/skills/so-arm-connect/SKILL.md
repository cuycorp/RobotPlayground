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
| Adapter serials | `5B14033769`, `5876042951` (leader/follower mapping: confirm by unplugging one; record it in the profile) |
| Stable path | `/dev/serial/by-id/usb-1a86_USB_Single_Serial_<serial>-if00` |
| Calibration | `~/.cache/huggingface/lerobot/calibration/robots/so_follower/magnus_follower.json`, `.../teleoperators/so_leader/magnus_leader.json` |
| LeRobot | 0.5.2, conda env `lerobot` (`~/miniconda3/envs/lerobot`), editable checkout `~/lerobot` |
| Camera | Integrated webcam `0c45:671b`, use `fourcc=MJPG` (all USB devices share one USB 2.0 bus) |

## The chain

1. **USB** — `lsusb | grep 1a86:55d3` shows one line per plugged arm. Missing: cable, power, or a dead port.
2. **Driver** — `journalctl -k -n 50 | grep -E "ttyACM|cdc_acm"` shows the bind. brltty is inactive on this machine; only revisit it if `ttyUSB` devices vanish.
3. **Permission** — user is in `dialout`; `ls -l /dev/ttyACM*` must show group `dialout`.
4. **Name** — always pass the `/dev/serial/by-id/...` path. `ttyACM<n>` numbers follow plug order and go stale.
5. **Port busy** — `fuser /dev/ttyACM*` must be empty. LeLab, phosphobot, or a crashed lerobot process can hold it.
6. **Motors** — the bus answers on all 6 IDs (1-6) at 1 Mbps; a partial answer means a loose daisy-chain cable or low supply voltage.
7. **Calibration** — the file `<calibration root>/<robot name>/<id>.json` exists. Robot name is `so_follower` / `so_leader` for both SO-100 and SO-101 types in 0.5.2; pass `--robot.id=magnus_follower`, `--teleop.id=magnus_leader`.
8. **Version** — run lerobot from the `lerobot` env only. LeLab bundles its own LeRobot (v0.7.0) and its own port cache.

Done when every link reports pass with its evidence, or the first failing link is named with its fix.

## LeLab gotchas

LeLab is SO-101-only and stores ports by kernel name in `~/.cache/huggingface/lerobot/ports/{leader,follower}_port.txt` (found holding a stale `/dev/ttyACM4`). If the user wants LeLab, overwrite those files with the by-id paths; prefer the lerobot CLI.

## Teleop check command

```bash
conda run -n lerobot lerobot-teleoperate \
  --robot.type=so100_follower --robot.port=/dev/serial/by-id/<follower> --robot.id=magnus_follower \
  --teleop.type=so100_leader  --teleop.port=/dev/serial/by-id/<leader>  --teleop.id=magnus_leader
```
