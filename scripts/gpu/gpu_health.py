#!/usr/bin/env python3
"""MX150 health report, built from the kernel journal (no sudo needed).

For every boot the journal still holds, count:
  nv      - the NVIDIA GPU enumerated on the PCI bus   ("[10de:" in the kernel log)
  port    - messages from its PCIe root port 00:1c.0
  broken  - "broken device, retraining non-functional downstream link"
  rxerr   - PCIe physical-layer receiver errors (AER RxErr)

Usage:  python3 scripts/gpu/gpu_health.py [--last N]
"""
import argparse
import re
import subprocess
from dataclasses import dataclass


@dataclass
class BootStats:
    index: int
    date: str
    nv: int
    port: int
    broken: int
    rxerr: int


def classify_boot(s: BootStats) -> str:
    """Return a verdict for one boot: "absent", "degraded" or "healthy".

    TODO(you): decide where "degraded" starts. Things to weigh:
      - nv == 0 means the GPU never showed up: that one is easy.
      - A few correctable RxErr can come from PCIe power saving (ASPM) and are
        harmless; thousands per boot (this laptop logged up to 4,954) are not.
      - "broken" > 0 means the kernel had to retrain a dead link at 2.5 GT/s.
    Your thresholds decide whether `setup_mx150.sh` should trust the card.
    """
    raise NotImplementedError


def boots() -> list[tuple[int, str]]:
    out = subprocess.run(["journalctl", "--list-boots", "--no-pager"],
                         capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines()[1:]:
        m = re.match(r"\s*(-?\d+)\s+\S+\s+\w+\s+(\d{4}-\d{2}-\d{2})", line)
        if m:
            rows.append((int(m.group(1)), m.group(2)))
    return rows


def stats_for(index: int, date: str) -> BootStats:
    log = subprocess.run(["journalctl", "-k", "-b", str(index), "--no-pager"],
                         capture_output=True, text=True).stdout
    return BootStats(index, date,
                     nv=log.count("[10de:"),
                     port=log.count("0000:00:1c"),
                     broken=log.count("broken device"),
                     rxerr=log.count("RxErr"))


def current_bus_has_gpu() -> bool:
    out = subprocess.run(["lspci", "-nn"], capture_output=True, text=True).stdout
    return "[10de:" in out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--last", type=int, default=30, help="how many recent boots to scan")
    args = ap.parse_args()

    print(f"{'boot':>5}  {'date':10}  {'nv':>3} {'port':>6} {'broken':>6} {'rxerr':>6}  verdict")
    for idx, date in boots()[-args.last:]:
        s = stats_for(idx, date)
        try:
            verdict = classify_boot(s)
        except NotImplementedError:
            verdict = "? (implement classify_boot)"
        print(f"{s.index:>5}  {s.date:10}  {s.nv:>3} {s.port:>6} {s.broken:>6} {s.rxerr:>6}  {verdict}")

    print("\nRight now:", "MX150 is on the PCI bus" if current_bus_has_gpu()
          else "MX150 is NOT on the PCI bus (see docs PDF, section 8)")


if __name__ == "__main__":
    main()
