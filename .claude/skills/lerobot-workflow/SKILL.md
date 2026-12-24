---
name: lerobot-workflow
description: Recording datasets, pushing to the Hugging Face Hub, training policies, or running a trained policy on the SO-100 with LeRobot. Use for any record / train / eval / deploy step of the data-to-policy loop.
---

# LeRobot data-to-policy loop

The loop is **record -> push -> train -> deploy**. Every hop goes through the Hugging Face Hub (user `cuycorp`); the laptop and the GPU machine never exchange files directly.

## Where each hop runs

| Hop | Runs on | Why |
|---|---|---|
| record, teleop, replay | laptop | USB, real time |
| push / pull | Hub | single source of truth for data and checkpoints |
| train | rented GPU through SkyPilot (Nebius first), see [nebius.md](nebius.md) | laptop CPU: 6.4 s per training step, ~7 days per ACT run |
| deploy | laptop robot client + remote policy server, see [remote-inference.md](remote-inference.md) | ACT on CPU is ~1.2 s per chunk; VLAs need a GPU |

Local training is limited to a **smoke test**: `--steps=10 --policy.device=cpu`, which proves the config before renting a GPU.

## Commands (written for 0.5.2; the project targets 0.7.0 in Docker)

Run inside the project container and confirm flags with `--help`; `--dataset.*` names below exist in 0.7.0, where `--dataset.no_stamp=true` keeps the dataset name without a date. Connection paths come from the [so-arm-connect](../so-arm-connect/SKILL.md) skill.

Record, in this project: `make record EPISODES=5`, then `make replay EPISODE=1` (`src/rp/recording.py`). The raw LeRobot command, for comparison:
```bash
lerobot-record \
  --robot.type=so100_follower --robot.port=<follower by-id> --robot.id=so100-fc \
  --robot.cameras='{exterior: {type: opencv, index_or_path: /dev/video20, width: 640, height: 480, fps: 30}}' \
  --teleop.type=so100_leader --teleop.port=<leader by-id> --teleop.id=so100-fc \
  --dataset.repo_id=cuycorp/<name> --dataset.single_task="<task sentence>" \
  --dataset.num_episodes=50 --dataset.episode_time_s=30 --dataset.reset_time_s=15 \
  --dataset.push_to_hub=true
```
Add `--resume=true` to append to an existing dataset.

Train (smoke test locally, real run on the rented GPU):
```bash
lerobot-train --dataset.repo_id=cuycorp/<name> --policy.type=act \
  --policy.device=cuda --policy.repo_id=cuycorp/<policy-name> --policy.push_to_hub=true \
  --output_dir=outputs/train/<run> --job_name=<run> --steps=100000 --save_freq=10000 --save_checkpoint_to_hub=true \
  --trackio.enable=true --trackio.space_id=cuycorp/rp-training
```

Visualize: `lerobot-dataset-viz --repo-id cuycorp/<name> --episode-index 0` (local rerun) or the LeRobot dataset visualizer Space.

## Conventions

- Dataset names: `cuycorp/so100_<task>`, public; policy names: `cuycorp/<policy>_<dataset-name>`. First task: `so100_cube_in_box`, instruction "Put the cube in the box", policy ACT.
- `--save_checkpoint_to_hub=true` is required on rented machines: they delete themselves, and LeRobot does not upload intermediate checkpoints by default.
- Adding the wrist camera later means new recordings and a new training run.
- One task per dataset; the `single_task` sentence is the VLA prompt later, so write it as an instruction.
- Cameras keep the same names, resolution and rotation between recording and deployment.
