"""GPU module, question 1: what will it cost? Writes the answer to /state for the app.

The provider, GPU and CPU count are read from train.yaml, so that file stays the only place to change.
"""
import contextlib
import io
import json
import pathlib
from datetime import datetime, timezone

import yaml

OUT = pathlib.Path("/state/gpu.json")
KEY_FILES = {"nebius": ["~/.nebius/credentials.json", "~/.nebius/NEBIUS_TENANT_ID.txt"]}


def main():
    from sky import catalog

    res = yaml.safe_load(open("train.yaml"))["resources"]
    provider, (gpu, count) = res["infra"], res["accelerators"].split(":")
    min_cpus = float(str(res.get("cpus", 0)).rstrip("+"))
    with contextlib.redirect_stdout(io.StringIO()):  # SkyPilot prints progress codes meant for its own CLI
        found = catalog.list_accelerators(name_filter=f"^{gpu}$", clouds=provider, quantity_filter=int(count))
    offers = [o for group in found.values() for o in group if o.price and (o.cpu_count or 0) >= min_cpus]
    if not offers:
        raise SystemExit(f"{provider} does not offer {count} x {gpu} with {min_cpus:.0f}+ CPUs. Change gpu/train.yaml.")
    best = min(offers, key=lambda o: o.price)
    missing = [f for f in KEY_FILES.get(provider, []) if not pathlib.Path(f).expanduser().exists()]
    OUT.write_text(json.dumps({
        "provider": provider, "gpu": f"{count} x {gpu}", "machine": best.instance_type, "usd_per_hour": best.price,
        "keys_missing": missing, "keys_known": provider in KEY_FILES,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, indent=2))
    print(f"{provider}: {count} x {gpu} costs ${best.price:.2f} per hour before tax. Saved to state/gpu.json")


if __name__ == "__main__":
    main()
