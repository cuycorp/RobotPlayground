# RobotPlayground

## 1. Product

**RobotPlayground an E2E web application that integrates the entire pipeline of traning a robot arms with AI.**

### Target user

People who learn robot learning at home: they have a leader and a follower SO-100 arm, a Linux laptop without a strong GPU, and a phone to use as a camera.

### Problem

- **Connections break without a clear reason.** Linux names the arms in the order you plug them in, so `/dev/ttyACM0` can be the leader today and the follower tomorrow. The error rarely says if the cable, the power, a motor or the calibration is the cause.
- **Settings are typed again and again.** Ports, camera, calibration and dataset names go into long commands, and one mistake can spoil a recording.
- **A laptop is too slow for training.** Renting a GPU adds another tool, and a machine that you forget to stop keeps costing money.

### Solution

| What you get | How it works | State |
|---|---|---|
| The arms are always recognised | Each arm is found by the serial number of its USB adapter, not by its port | Works |
| You see where a connection breaks | The doctor checks each link from the cable to the calibration. It shows the evidence and the next step | Works |
| Move, record and replay | One command or one button each. They start only if every check is green | Works |
| Share the dataset | Send the demonstrations to the Hugging Face Hub | Planned, slice 7 |
| Train on a rented GPU | You approve a plan with time and cost first. The machine is switched off at the end | Planned, slice 8 |
| Run the policy on the arm | On the laptop, or on a rented GPU if the laptop is too slow | Planned, slice 9 |
| Know the arm | A 3D view with the parts pulled apart, the motors and sensors, and how far each joint can turn | Works |
| Try it without risk | A 3D twin of the arm in the browser, and a public demo site | Planned, slices 10 and 11 |

The first task is **put the cube in the box**: record it, train the policy ACT on it, and watch the arm do it alone.

## 2. Requirements

### Hardware

- Two SO-100 arms, a leader and a follower, each with its own power supply and USB data cable
- A laptop or PC with two free USB sockets. No GPU is needed
- A phone with the DroidCam app, and a stand that keeps it in one place. It is needed for recording, not for the first movement
- For the first task: one cube, one box, and tape to mark their places

### Software

| Software | What it is for |
|---|---|
| Linux (tested on Ubuntu 25.10) | The containers need direct access to the USB devices |
| Docker with Docker Compose (tested with 29.4 and 5.1) | Runs everything else. LeRobot and Python are not installed on the laptop |
| `git`, `make` | Download the project and run its short commands |
| `fuser` (package `psmisc`) | Shows which program uses the port of an arm |
| [DroidCam client](https://droidcam.app) and `v4l2loopback` | Turn the phone into a camera that Linux can read |

Your Linux user needs the user id 1000, which the first user of an Ubuntu computer has. Check it with `id -u`.

### Accounts

No account is needed to move, record and replay. Later slices need a [Hugging Face](https://huggingface.co) token (slice 7) and an account at a GPU provider (slice 8, Nebius first).

## 3. Architecture

One Python core does the work. The `rp` command and the web app only show what it answers, so the terminal and the screens always say the same.

### Hardware stack

| Part | Choice | What it does | State |
|---|---|---|---|
| Arms | 2 × SO-100 | You move the leader, the follower does the task | In use |
| Motors | Feetech STS3215, 6 per arm | Move the joints and report their position | In use |
| Arm adapters | 2 × WCH CH343, USB | Join the motors to the USB cable. Their serial number identifies the arm | In use |
| Exterior camera | Phone with DroidCam, 640 × 480, 30 fps | Sees the whole table | In use |
| Wrist camera | Not chosen yet | Close view of the gripper. Its place in the profile is empty | Optional, later |
| Computer | Dell Inspiron 7586, Intel i7-8565U, 14 GB memory | Moves the arms, records, runs the app | In use |
| Training GPU | NVIDIA L40S, rented | Trains the policy | Planned, slice 8 |

### Software stack

| Layer | Choice | What it does | State |
|---|---|---|---|
| Robot library | LeRobot 0.7.0 | Drives the arms, records datasets, trains and runs policies | In use |
| Motors | rustypot, pyserial | Talk to the motors | In use |
| Camera | OpenCV, v4l2loopback, DroidCam | Read the picture of the phone | In use |
| Finding devices | pyudev | Reads USB serial numbers | In use |
| Core and commands | Python 3.12, Typer, Pydantic | The `rp` command, and the check of the profile file | In use |
| App server | FastAPI, Uvicorn | Connects the screens to the core | In use |
| History | SQLite | Keeps every doctor check | In use |
| Screens | React 19, TypeScript, Vite, Tailwind, shadcn/ui | The web app | In use |
| Packaging | Docker Compose | Two containers: `app` (arms, camera, screens) and `gpu` (renting). Their libraries cannot be installed together | In use |
| Tests | pytest, Vitest | Test the core and the screens | In use |
| GPU rental | SkyPilot 0.15, Nebius first | Reads GPU prices now, rents machines later. The provider is one line in `gpu/train.yaml` | Prices only |
| Sharing | Hugging Face Hub | Home of datasets and policies | Planned, slice 7 |
| Policy and charts | ACT, Trackio | Learn the task, and show the progress of the training | Planned, slice 8 |
| 3D drawing | Three.js, shapes from MuJoCo Menagerie and SO-ARM100 | The leader and the follower on the screen Arm specs: each joint moving in its range, the parts apart, and all parts seen from above | In use |
| Simulator | MuJoCo in the browser | The 3D twin of the arm | Planned, slice 10 |

### Modules

| Module | What it answers or does | Code | State |
|---|---|---|---|
| Registry | What is plugged in, and which arm is it? | `src/rp/registry.py`, `profile.py` | Works |
| Doctor | Where does the connection break? | `src/rp/doctor.py`, `checks.py`, `motors.py`, `calibration.py`, `cameras.py`, `history.py` | Works |
| Session | Teleoperation, recording and replay | `src/rp/session.py`, `recording.py`, `live.py`, `launcher.py`, `reservation.py` | Works |
| Budget | How much credit is left, and what will the task cost? | `src/rp/budget.py` | Credits and estimates work. The training plan comes in slice 8 |
| Web app | The screens Start, Devices, Arm specs, Session and Doctor log | `src/rp/web.py`, `watch.py`, `frontend/` | Works. More screens come with their slices |
| GPU | Rent a machine, train, switch it off | `gpu/` | Reads prices. Training comes in slice 8 |
| Hub | Send and fetch datasets and policies | | Planned, slice 7 |
| Remote | The policy runs on a rented GPU, the laptop moves the arm | | Planned, slice 9 |
| Arm specs | What is the arm made of, and how far can each joint move? | `src/rp/specs.py`, `src/rp/arms/so100.yaml` | Works |
| Sim | The 3D twin | | Planned, slice 10 |
| Live site | A public demo without control of the real arms | | Planned, slice 11 |

The settings of the robot are in one file, [`profiles/so100-fc.yaml`](profiles/so100-fc.yaml). The full plan is in the [project definition](docs/RobotPlayground_Project_Definition_v7.pdf), and the words of the project are in the [glossary](GLOSSARY.md).

## 4. Quick start

Type `make` to see all commands.

### Install

```sh
git clone https://github.com/cuycorp/RobotPlayground.git
cd RobotPlayground
mkdir -p ~/.cache/huggingface   # calibrations and recordings are kept here
make setup                      # creates .env
make build                      # builds the containers, about 4 GB
```

### Connect your arms (once)

1. In `profiles/so100-fc.yaml`, set both `usb_serial` values to `null`. The file holds the serial numbers of the author's arms.
2. Switch on the power of both arms.
3. Plug in the USB cable of the **leader** only, then run `make assign ROLE=leader`.
4. Plug in the **follower** too, then run `make assign ROLE=follower`.
5. Calibrate each arm and follow the text on the screen. The arm goes limp, so hold it:

   ```sh
   make calibrate ROLE=leader
   make calibrate ROLE=follower
   ```

6. Check both arms. Every line must be green:

   ```sh
   make doctor ARM=leader
   make doctor ARM=follower
   ```

### Move

> **Before the follower moves:** clear the table around it and keep one hand near its power switch. At the end of every session it goes limp and drops, so finish in a resting pose.

```sh
make teleop SECONDS=10          # the follower copies the leader
```

### Record and replay

1. Connect the phone and the laptop to the same Wi-Fi and open DroidCam on the phone.
2. Run `make camera-driver` once. It asks for your password and installs the virtual camera.
3. Run `make camera IP=<address in DroidCam>` and keep this terminal open. Later, `make camera` is enough.
4. In a second terminal:

   ```sh
   make doctor                  # both arms and the camera must be green
   make record EPISODES=5       # → start or finish, ← redo, Esc stop
   make replay EPISODE=1        # the follower repeats the first one alone
   ```

Before the replay, put the cube back where it was in the recording. The dataset is saved in `~/.cache/huggingface/lerobot/`, under the name in the profile.

### Use the app

```sh
make app
```

Open <http://localhost:8000>. The screens show the arms, the camera and every check, and the Session screen starts the same teleoperation, recording and replay. Only your own computer can open this address.

### If something fails

Run `make doctor`. It stops at the first broken link and tells you the next step.
