#!/usr/bin/env bash
# Activate the GeForce MX150 (Pascal, GP108, sm_61) for CUDA work.
#
# Run it yourself in a terminal (needs sudo):   bash scripts/gpu/setup_mx150.sh
# After the reboot it asks for:                 bash scripts/gpu/setup_mx150.sh --verify
#
# It refuses to touch drivers while the GPU is missing from the PCI bus,
# because no driver can activate a device the hardware does not present.
set -euo pipefail

DRIVER=nvidia-driver-580      # 580 is the last NVIDIA branch that supports Pascal.
                              # Not the -open variant: open kernel modules need Turing or newer.
VENV="$HOME/.venvs/mx150"     # Separate env: the conda 'lerobot' env keeps its CUDA 12.8 torch.
TORCH_INDEX=https://download.pytorch.org/whl/cu126   # cu126 is the last PyTorch build with sm_61.

gpu_present() { lspci -nn | grep -q '\[10de:'; }

if [[ "${1:-}" == "--verify" ]]; then
  nvidia-smi
  command -v uv >/dev/null || { echo "uv not found"; exit 1; }
  uv venv -q "$VENV" --python 3.12
  uv pip install -q --python "$VENV/bin/python" "torch<2.15" --index-url "$TORCH_INDEX"
  "$VENV/bin/python" - <<'EOF'
import time, torch
assert torch.cuda.is_available(), "CUDA not available to torch"
print("device:", torch.cuda.get_device_name(0), "capability:", torch.cuda.get_device_capability(0))
x = torch.randn(2048, 2048, device="cuda"); torch.cuda.synchronize(); t = time.perf_counter()
for _ in range(20): x @ x
torch.cuda.synchronize(); print(f"fp32 GFLOPS: {20*2*2048**3/(time.perf_counter()-t)/1e9:.0f}")
EOF
  exit 0
fi

if ! gpu_present; then
  cat <<'MSG'
The MX150 is not on the PCI bus, so there is nothing for a driver to bind to.
The journal shows its PCIe link degrading from July and the device gone since 2026-11-03.

Try, in this order, then re-run this script:
  1. Power drain: shut down, unplug the charger, hold the power button 30 s, boot on AC power.
  2. BIOS (F2): "Load Defaults", save, reboot.
  3. Dell ePSA diagnostics (F12 -> Diagnostics): it tests the video hardware and gives an error code.

If the card still does not appear, it is a hardware fault (GPU or its solder joints).
Repairing it means a motherboard replacement, which costs more than the 2 GB MX150 is worth for this project.
MSG
  exit 1
fi

echo "MX150 found on the PCI bus:"; lspci -nn | grep '\[10de:'
errs=$(journalctl -k -b 0 --no-pager | grep -c 'RxErr' || true)
if (( errs > 50 )); then
  echo "WARNING: $errs PCIe receive errors this boot. The link is unstable;"
  echo "do not use this GPU for live robot control (it can drop off the bus mid-run)."
fi

sudo apt-get update
sudo apt-get install -y "$DRIVER" nvidia-prime
sudo prime-select on-demand     # Intel drives the display; NVIDIA only runs CUDA jobs.
echo "Installed $DRIVER. Reboot, then run: bash scripts/gpu/setup_mx150.sh --verify"
