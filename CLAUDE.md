# RobotPlayground

A thin, transparent layer over LeRobot for two SO-100 arms (leader + follower) and cameras: device profiles keyed by USB serial, a `rp doctor` that shows where a connection breaks, and one-command hops to the Hugging Face Hub, Nebius GPUs and a MuJoCo twin. The full definition, comparisons and roadmap are in `docs/RobotPlayground_Project_Definition.pdf`.

The user is learning robot learning. Work in small runnable steps (their own rule: "less planning, more practice") and leave the meaningful design decisions in the code to them.

## Where work runs

This laptop (Dell Inspiron 7586, i7-8565U, 14 GB) has **no usable GPU**: the MX150's PCIe link failed and it has been absent from the bus since 2026-11-03. Place every task by this rule:

- USB or under 50 ms (teleop, record, calibration, doctor, MuJoCo, URDF Studio): laptop.
- GPU for more than a few minutes (training, VLA inference, parallel sim): Nebius VM.
- Anything kept or shared (datasets, checkpoints, demo pages): Hugging Face Hub, user `cuycorp`.

Local training is a smoke test only (`--steps=10`).

## Architecture rules

- One Python core; the `rp` CLI and the later web GUI (FastAPI + React/shadcn, Rerun for live streams) are both thin clients of it. GUI code holds no robot logic.
- Wrap LeRobot; build configs from profiles and call its APIs. Never fork or patch it.
- A device is identified by USB serial (fallback: physical port path), resolved to `/dev/serial/by-id/...` at connect time. `ttyACM<n>` names are never stored.
- Every check returns pass/fail, the evidence (command + output) and a fix hint. Surfacing evidence is the product.
- Secrets (`HF_TOKEN`, Nebius credentials) come from the environment, never from files in the repo.
- Every script that starts a Nebius VM stops it in a `finally` / `trap EXIT` block.

## Environment

- LeRobot 0.5.2 lives in conda env `lerobot` (editable checkout `~/lerobot`). Confirm CLI flags against that checkout, not memory: names changed across versions (e.g. calibration dirs `so_follower/`, not `so100_follower/`).
- Docker 29 and `uv` are installed. Generated helper artifacts go under `scripts/`, not the repo root.

## Skills

- `so-arm-connect`: the connection chain and this machine's verified device facts. Use before any hardware session.
- `lerobot-workflow`: record -> push -> train (Nebius) -> deploy (async inference), with verified commands.
- `huggingface-skills` plugin (`hf-cli` etc.): Hub repos, Spaces, Trackio.

## Roadmap

P0 by-id paths and udev -> P1 registry + `rp doctor` -> P2 record + Hub -> P3 Nebius training -> P4 remote inference -> P5 MuJoCo twin (parallel) -> P6 Zenoh only if a second machine appears. Task and policy research (the SO-100 chess player) lives in `~/Desktop/Robotics/Modern-Robot-Learning`; this repo is its infrastructure.
