"""The rp command. It only prints what the modules answer."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from rp import budget, checks, profile

app = typer.Typer(no_args_is_help=True, add_completion=False, help="RobotPlayground: connect, record, train and show so100-fc.")
out = Console()
ROOT = Path(os.environ.get("RP_ROOT", "/app"))
STATE = ROOT / "state"
ICON = {"green": "✔", "yellow": "✋", "red": "✘"}


def tax() -> float:
    return float(os.environ.get("TAX_PERCENT") or 0)


@app.callback()
def main() -> None:
    """Keeps 'rp status' a sub-command even while there are few commands."""


@app.command()
def status() -> None:
    """Credits, expected cost and missing keys."""
    robot = profile.load(ROOT / "profiles", os.environ.get("RP_ROBOT") or "so100-fc")
    out.print(f"\n[bold]{robot.name}[/bold]   Task: {robot.task.instruction}\n")

    results = [checks.lerobot(), checks.hugging_face(), checks.gpu_prices(STATE), checks.gpu_key(STATE),
               checks.credits(STATE, tax(), date.today()), checks.run_limit(STATE, tax(), robot.budget.max_run_usd)]
    table = Table("Part", "State", "Evidence", "Your next step", box=None, pad_edge=False, padding=(0, 3, 0, 0))
    for c in results:
        table.add_row(c.name, f"[{c.colour}]{ICON[c.colour]} {c.word}[/]", c.evidence, c.next_step)
    out.print(table)

    gpu = budget.load(STATE, budget.GPU_FILE)
    if gpu:
        costs = Table("Expected cost", "Lowest", "Highest", box=None, pad_edge=False, padding=(0, 3, 0, 0))
        for step in budget.CUBE_TASK:
            low, high = budget.cost(step, gpu["usd_per_hour"], tax())
            costs.add_row(step.name, f"${low:.2f}", f"${high:.2f}")
        low, high = budget.total(gpu["usd_per_hour"], tax())
        costs.add_row("[bold]Whole task[/]", f"[bold]${low:.2f}[/]", f"[bold]${high:.2f}[/]")
        out.print()
        out.print(costs)
        out.print(f"[dim]Estimate, {tax():g}% tax included. The speed test in slice 8 replaces it with a measurement.[/]\n")
    if any(c.colour == "red" for c in results):
        raise typer.Exit(1)


@app.command()
def balance(dollars: float = typer.Argument(min=0, help="What the billing page of your GPU provider shows")) -> None:
    """Save your GPU credit balance."""
    budget.save_balance(STATE, dollars, date.today())
    out.print(f"Saved: ${dollars:.2f}, typed today.")
