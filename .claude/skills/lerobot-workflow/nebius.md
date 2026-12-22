# Training on a rented GPU (Nebius first)

Jobs go through **SkyPilot** in the `gpu` container, so the provider is one line (`infra:`) in `gpu/train.yaml`. The reference file is in section 4 of the v3 PDF. Keep these in it:

- `autostop: {idle_minutes: 10, down: true}`, `max_hourly_cost`, and `timeout 6h` around the training command.
- Its own Python 3.12 from `uv`: LeRobot 0.7 needs >=3.12 and SkyPilot otherwise uses the host's Python (3.10 on Ubuntu 22.04 hosts).
- `HF_TOKEN` under `secrets:`, filled from `.env`.

SkyPilot reads `~/.nebius/credentials.json` and `~/.nebius/NEBIUS_TENANT_ID.txt`. RunPod and Lambda machines can only be deleted, not paused. Renting always needs the user's approval; run the 15-minute speed test (about $0.39) first. The steps below cover direct Nebius use and the same safety rules.

Nebius GPU time is paid from the user's credits, so every run has a **teardown**: the VM stops when training ends, fails, or is interrupted. A run without a guaranteed teardown is not ready to launch.

## Steps

1. Smoke test on the laptop (`--steps=10 --policy.device=cpu`). Done when it writes a checkpoint.
2. Pick the GPU: L40S for ACT / Diffusion Policy; H100 for SmolVLA, pi0, GR00T. Preemptible is about half price and needs `--resume=true` plus regular checkpoints uploaded to the Hub.
3. Confirm the Nebius CLI syntax with `nebius --help` and the Nebius docs before writing commands; do not reuse remembered flags.
4. On the VM run the same pinned LeRobot version as the laptop container (`huggingface/lerobot-gpu` only publishes a moving `latest`), with `HF_TOKEN` passed as an environment variable (never baked into an image or committed).
5. Train with `--policy.push_to_hub=true`, so the checkpoint lands on the Hub, not on the VM disk.
6. Teardown with `nebius compute instance stop --id <VM_ID>` in a `finally` / `trap ... EXIT` block of the launching script, plus a time limit on the VM that calls the same command. Never use Linux `shutdown`: Nebius restarts the VM and keeps charging. Then confirm the VM state is stopped, and delete its disk once the policy is on the Hub (disks are billed while stopped).

Done when the checkpoint is on the Hub and the VM is confirmed stopped.

## Login

In a container the CLI logs in with a service-account key file: `nebius profile create --endpoint api.nebius.cloud --service-account-file <file> --parent-id $NEBIUS_PROJECT_ID --profile so100-fc`. Docs: docs.nebius.com/cli/no-browser

## Cost reference (docs.nebius.com/compute/resources/pricing, checked 2026-12-19)

H100 $4.50/h. L40S $1.35/h + CPU/RAM, about $1.55/h with 8 vCPU / 32 GiB. Preemptible L40S about $0.75/h; preemptible prices move during the day. Both only in `eu-north1`. One ACT run (100k steps) is an estimated 2-6 GPU-hours. An H100 left idle for 8 hours costs $36.
