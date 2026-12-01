# Training on Nebius

Nebius GPU time is paid from the user's credits, so every run has a **teardown**: the VM stops when training ends, fails, or is interrupted. A run without a guaranteed teardown is not ready to launch.

## Steps

1. Smoke test on the laptop (`--steps=10 --policy.device=cpu`). Done when it writes a checkpoint.
2. Pick the GPU: L40S for ACT / Diffusion Policy; H100 for SmolVLA, pi0, GR00T. Preemptible is about half price and needs `--resume=true` plus `--save_freq` around 5000.
3. Confirm the Nebius CLI syntax with `nebius --help` and the Nebius docs before writing commands; do not reuse remembered flags.
4. On the VM run the `huggingface/lerobot-gpu` image with `HF_TOKEN` passed as an environment variable (never baked into an image or committed).
5. Train with `--policy.push_to_hub=true`, so the checkpoint lands on the Hub, not on the VM disk.
6. Teardown in a `finally` / `trap ... EXIT` block of the launching script, then confirm the VM state is stopped.

Done when the checkpoint is on the Hub and the VM is confirmed stopped.

## Cost reference (Nov 2026 list prices, check nebius.com/prices)

H100 ~$4.50/h, L40S ~$1.55/h, L40S preemptible ~$0.74/h. One ACT run (100k steps) is roughly 2-6 GPU-hours. An H100 left idle overnight burns ~$36.
