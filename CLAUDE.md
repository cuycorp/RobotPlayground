# RobotPlayground

A thin, transparent layer over LeRobot for two SO-100 arms (leader + follower) and cameras. The robot is named **`so100-fc`** in profiles, calibration ids, the app and commands. It provides device profiles keyed by USB serial, a `rp doctor` that shows where a connection breaks, and one-command hops to the Hugging Face Hub, a rented GPU (Nebius first) and a MuJoCo twin. The full definition, technology stack, comparisons and roadmap are in `docs/RobotPlayground_Project_Definition_v7.pdf` (v1 to v6 are superseded; source in `docs/report/v7/`). Existing versions are never modified; a change means a new version: see `.claude/rules/project-definition-pdf.md`.

The first task is **put the cube in the box**: dataset `cuycorp/so100_cube_in_box` (public), policy ACT, `cuycorp/act_so100_cube_in_box`. This project stands alone; it does not depend on the user's other robotics repos.

The user is learning robot learning. Work in small runnable steps (their own rule: "less planning, more practice") and leave the meaningful design decisions in the code to them.

## Where work runs

This laptop (Dell Inspiron 7586, i7-8565U, 14 GB) has **no usable GPU**; treat it as CPU-only and do not plan around a local one. Place every task by this rule:

- USB or under 50 ms (teleop, record, calibration, doctor, MuJoCo, URDF Studio): laptop.
- GPU for more than a few minutes (training, VLA inference, parallel sim): rented GPU through the GPU module.
- Anything kept or shared (datasets, checkpoints, training charts via Trackio): Hugging Face Hub, user `cuycorp`.

Local training is a smoke test only (`--steps=10`).

## Architecture rules

- One Python core; the `rp` CLI and the GUI are both thin clients of it. GUI code holds no robot logic. Every word about a check comes from `src/rp/checks.py`, so the screens and the terminal say the same.
- The GUI is a **local web app** (FastAPI + React/shadcn) served on `127.0.0.1:8000` from the container; not a desktop app. A **public showcase** of the same frontend (demo mode) is published to GitHub Pages: it holds no keys, no arm control and no GPU buttons, and reads only public Hugging Face data.
- The GitHub repo is **public**: nothing private goes in commits, recordings or screenshots.
- LeLab is not used: not run, forked or copied.
- Everything runs in **Docker Compose**, as two services: `app` (LeRobot, arms, GUI) and `gpu` (SkyPilot, provider keys, no device access). They stay separate because LeRobot 0.7.0 and SkyPilot 0.15 cannot be installed together. Device access needs `/dev:/dev`, `device_cgroup_rules` for majors 166 (serial) and 81 (video), and `group_add` 20 and 44.
- Wrap LeRobot; build configs from profiles and call its APIs. Never fork or patch it.
- An arm is found by the USB serial of its adapter (the board, not the cable), resolved to `/dev/serial/by-id/...` at connect time. `ttyACM<n>` names are never stored.
- Every check returns pass/fail, the evidence (command + output) and a fix hint. Surfacing evidence is the product.
- Secrets live in a gitignored `.env` loaded by Compose; commit only `.env.example`. Nebius needs a service-account key *file*: it stays in `~/.nebius/credentials.json`, outside the repo. Never print or commit a secret value.
- **The GPU provider is swappable.** App code talks only to the GPU module, which answers five questions: what will it cost, start this job, how is it going, stop and delete it, how much credit is left. SkyPilot does the work; the provider is the `infra:` line in `gpu/train.yaml`. No provider name in app code.
- The Start screen and `rp status` show credits and the expected spending for the task before anything is rented. Nebius has no balance endpoint, so the user types the balance and the app subtracts run costs.
- No spending limit. Before every paid run the user reads a **Training plan** (dataset, steps, GPU, time, cost with tax, credits before and after) and approves it; `rp train` shows the same plan and waits for "yes". A run is stopped by checking its progress on the rented machine; the last resort is a time limit of twice the planned time, not a fixed 6 hours (slice 8).
- An arm is checked in layers, one per slice: board (1), motors (2), calibration (3). It is "Ready" only when all three pass; an untested layer is grey, "Not checked yet". Before any movement, `rp` compares the motors with both calibration files (read only) and refuses to start if an arm holds the other arm's calibration; LeRobot's "Press ENTER" prompt would overwrite it.
- Cameras: the exterior camera is the user's phone (DroidCam over Wi-Fi or USB -> `/dev/video20`). The profile keeps `wrist: null`; every camera feature must handle one or two cameras, all 640x480 (ACT needs equal sizes).
- The simulator is MuJoCo in the browser (`@mujoco/mujoco`), so it also works on the public site.
- Every script that starts a rented VM stops it in a `finally` / `trap EXIT` block, and the VM also stops itself at a time limit. Use `nebius compute instance stop`; a Linux `shutdown` inside the VM makes Nebius restart it and keep charging.

## Commands

The `Makefile` holds short names for these: `make` lists them (`setup`, `build`, `prices`, `status`, `balance USD=50`, `devices`, `assign ROLE=leader`, `doctor`, `specs`, `calibrate ROLE=leader`, `teleop SECONDS=10`, `record EPISODES=5`, `replay EPISODE=1`, `camera`, `camera-driver`, `app`, `test`). Add a target when a slice adds a command, and show the short name to the user.

- `docker compose run --rm gpu`: read GPU prices into `state/gpu.json` (the two containers share only `state/`, which is gitignored).
- `docker compose run --rm app rp status`: credits, expected cost, missing keys. `... rp balance <dollars>` saves the balance.
- `docker compose run --rm app rp devices`: the leader and follower, found or not, with their port. `... rp devices --assign leader|follower` saves which adapter has that role in the profile, once per arm.
- `make doctor` (`ARM=follower` for one arm): checks 1 to 7 of the connection chain, from the cable to the calibration. It only reads. Use `make`, not `rp doctor` directly: the container cannot see which laptop program uses a port, so the Makefile looks first and passes `RP_PORT_PROGRAMS`.
- `make specs`: what the arms are made of, and the measured limit of each joint beside the 3D model. It reads the calibration files and opens no port. The screen **Arm specs** shows the same. The parts, motors, limits and pull-apart distances of a type of arm are in `src/rp/arms/<type>.yaml`; the 3D shapes are in `frontend/public/assets/arms/<type>/`. `only: leader` or `only: follower` marks what one arm alone has (handle and trigger, or the two jaws). The 3D joint movement uses the limits of the model, not the calibration, and never moves the real arm. When a joint turned too little is decided in `too_small()` in `src/rp/checks.py`.
- `make calibrate ROLE=leader|follower`: records the ruler of one arm through LeRobot, torque off. The previous file stays as `<name>.<date>.old`. Do not calibrate in the middle of recording a dataset.
- `make teleop SECONDS=10` (60 without a value): the follower copies the leader. It moves the arm, so the user runs it, not the agent. It starts only if all 7 checks are green for both arms and `max_step_degrees` is set in the profile. At the end the follower goes limp and drops.
- `make record EPISODES=5` (`SECONDS=30` for one, `READY=10` between two): adds demonstrations to the dataset of the profile, in `~/.cache/huggingface/lerobot/cuycorp/`. It needs all checks of both arms and of the camera green. Keys: → start or finish, ← redo, Esc stop. The user runs it.
- `make replay EPISODE=1`: the follower repeats a demonstration alone, after a question. It goes to the first pose at 30 degrees per second. Our episode numbers start at 1; LeRobot's start at 0. The user runs it.
- The **Session** screen starts the same `rp` commands as separate processes (`src/rp/launcher.py`). A running session, from the screen or the terminal, shares its state and takes button presses through small files in `state/` (`src/rp/live.py`). When the app stops, it stops the session first, so the torque goes off.
- Recording uses LeRobot's own `record_loop` and encodes the video while it records: about 0.3 s of waiting after an episode instead of 5.6 s, and 29.8 frames per second on this laptop. If the encoder loses a picture, the episode is not saved. The files are closed after every demonstration, so a power cut loses only the one that is being recorded. LeRobot alone closes them at the end of a session, and a power cut then makes the whole dataset unreadable.
- `make camera IP=<address in DroidCam>`: the phone becomes `/dev/video20` over Wi-Fi, until Ctrl-C. The address is kept in `state/phone_ip`, so later `make camera` is enough; `IP=usb` goes back to the cable. Over Wi-Fi the doctor skips the Phone check (adb), and the picture decides. It asks for the password once after each start of the laptop, to load the driver. The user runs it.
- The button **Connect** on Devices does the same as `make camera`: the app writes `state/camera_request`, and `scripts/watch_ports.sh` (part of `make app`) starts `scripts/phone_camera.sh app` on the laptop and answers in `state/camera_connection`. It never reconnects by itself, because Stop on the phone must stay a stop. `make camera-driver`, run once by the user, loads the driver at every start of the laptop.
- `make doctor CAMERA=exterior`: phone, camera device, picture, speed. Without `ARM` or `CAMERA`, the doctor checks both arms and every installed camera. An empty place is skipped.
- A virtual camera has **one reader at a time** (v4l2loopback 0.15). Everything that reads a camera first takes `reserve(state, reservation.camera(name))`. The app reads while a screen is open and lets go when a command waits. Recording does the same and opens the camera with `cameras.config()`, so a green check means recording works. Meanwhile the app shows the pictures of the recording.
- `make app`: the screens on `http://localhost:8000` (`rp serve`). USB is looked at every second without opening a port. The motors are asked only after a plug-in or a click on Check again. Use `make`, not `docker compose up`: it also writes `state/port_programs` (which laptop programs use a port) and `state/phone` (what adb says about the phone) every second. Without `port_programs` no check of an arm starts by itself.
- Everything that talks to the motors first takes `reserve()` (`src/rp/reservation.py`), a file lock in `state/` that works between containers. So the app never disturbs a teleoperation. A new command that opens a port must do the same.
- Every doctor check, from the terminal or the app, is kept in `state/history.db`.
- `make test`: pytest for `src/`, Vitest for `frontend/`. `src/` is mounted, so a change there needs only a restart of `make app`; a change in `frontend/` or in the dependencies needs `make build`. For work on the screens: `npm ci` once, then `npm run dev` in `frontend/`, with `make app` running.
- Provider, GPU and CPU count live only in `gpu/train.yaml`. Costs include `TAX_PERCENT` from `.env`.

## Environment

- The container pins LeRobot **0.7.0** (`LEROBOT_VERSION` in `.env`). Confirm CLI flags inside the container, not from memory: 0.7 drives the Feetech motors through `rustypot` (no `scservo_sdk`), replaced `async_inference` with `lerobot-policy-server` + `lerobot-rollout --inference.type=remote` (Zenoh transport), and appends a date to dataset names unless `--dataset.no_stamp=true`.
- The conda env `lerobot` holds 0.5.2, an unreleased development snapshot (`~/lerobot`). Leave it untouched.
- Docker 29 and `uv` are installed. Generated helper artifacts go under `scripts/`, not the repo root.

## Skills

- `so-arm-connect`: the connection chain and this machine's verified device facts. Use before any hardware session.
- `lerobot-workflow`: record -> push -> train (rented GPU) -> deploy (local or remote inference), with verified commands.
- `huggingface-skills` plugin (`hf-cli` etc.): Hub repos, Spaces, Trackio.

## GUI rules

- Nine tabs: Start, Devices, Arm specs, Session, Data, Training plan, Train, Sim, Doctor log; plus the public Live site.
- Status colours mean one thing everywhere: **green** = running/ready, **red** = not running/not connected/failed, **yellow** = needs a step from the user (e.g. a missing key). Always pair colour with an icon and a word.
- Label before code: say what a thing is and what it is for, then its value; technical ids (`1a86:55d3`) go last, as tags.

## Slices

Build one vertical slice at a time, test it with the user and the connected arms, and start the next only when it passes. Keep diagnosis and implementation steps in separate sections of any document.

0 Docker + `.env` base -> 1 see the arms -> 2 talk to motors -> 3 first teleop -> 4 Devices + Doctor log screens -> 5 phone camera -> 6 record -> 7 Hub -> 8 training -> 9 run the policy -> 10 MuJoCo twin -> 11 live site -> 12 arm specs (10, 11 and 12 any time after 4; 12 is best before 10, they share the 3D shapes). Details, expected results and failure tables are in Part B of the v7 PDF.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues on `cuycorp/RobotPlayground` (public), through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
