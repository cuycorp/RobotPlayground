"""The rp command. It only prints what the modules answer."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console
from rich.table import Table

from rp import budget, checks, doctor as chain, profile, registry
from rp.checks import Check
from rp.profile import Role

app = typer.Typer(no_args_is_help=True, add_completion=False, help="RobotPlayground: connect, record, train and show so100-fc.")
out = Console()
ROOT = Path(os.environ.get("RP_ROOT", "/app"))
STATE = ROOT / "state"
ICON = {"green": "✔", "yellow": "✋", "red": "✘", "grey": "○"}
ABOUT = {Role.leader: "the arm you move by hand", Role.follower: "the arm that does the work"}


def state(check: Check) -> str:
    style = "dim" if check.colour == "grey" else check.colour
    return f"[{style}]{ICON[check.colour]} {check.word}[/]"


def load_robot() -> profile.Profile:
    try:
        return profile.load(ROOT / "profiles", robot_name())
    except ValueError as error:
        profile_problem(error)


def profile_problem(error: ValueError) -> NoReturn:
    out.print(f"[red]{ICON['red']} Problem in profiles/{robot_name()}.yaml[/]", highlight=False)
    out.print(profile.explain(error), markup=False, highlight=False)
    raise typer.Exit(1)


def robot_name() -> str:
    return os.environ.get("RP_ROBOT") or "so100-fc"


def tax() -> float:
    return float(os.environ.get("TAX_PERCENT") or 0)


@app.callback()
def main() -> None:
    """Keeps 'rp status' a sub-command even while there are few commands."""


@app.command()
def status() -> None:
    """Credits, expected cost and missing keys."""
    robot = load_robot()
    out.print(f"\n[bold]{robot.name}[/bold]   Task: {robot.task.instruction}\n")

    results = [checks.lerobot(), checks.hugging_face(), checks.gpu_prices(STATE), checks.gpu_key(STATE),
               checks.credits(STATE, tax(), date.today()), checks.run_limit(STATE, tax(), robot.budget.max_run_usd)]
    table = Table("Part", "State", "Evidence", "Your next step", box=None, pad_edge=False, padding=(0, 3, 0, 0))
    for c in results:
        table.add_row(c.name, state(c), c.evidence, c.next_step)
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


@app.command()
def devices(assign: Role | None = typer.Option(None, help="Save the plugged-in adapter as this arm")) -> None:
    """Show the leader and the follower: found or not, and on which port."""
    robot, plugged = load_robot(), registry.adapters()
    if assign:
        return save_role(assign, robot, plugged)
    arms = registry.locate(robot, plugged)
    out.print(f"\n[bold]{robot.name}[/bold]")
    if not plugged:
        out.print("\nNo adapter is plugged in. Connect the USB cable of an arm; if it stays empty, try another cable.")

    boards = []
    for role, arm in arms.items():
        boards.append(checks.board(arm))
        show(f"{role.capitalize()}, {ABOUT[role]}", arm.adapter, [boards[-1], checks.motors_not_checked(), checks.calibration()])
    free_roles = [role for role, arm in arms.items() if not arm.usb_serial]
    for adapter in registry.without_role(robot, plugged):
        show("Adapter without a role", adapter, [checks.board_without_role(adapter, free_roles)])
    out.print()
    if any(b.colour == "red" for b in boards):
        raise typer.Exit(1)


@app.command()
def doctor(arm: Role | None = typer.Option(None, help="Check only this arm")) -> None:
    """Find where the connection to an arm breaks. Reads only; nothing moves."""
    robot = load_robot()
    arms, on_usb = registry.locate(robot, registry.adapters()), registry.adapters_on_usb()
    programs = os.environ.get("RP_PORT_PROGRAMS")  # make doctor fills it: the container cannot see the laptop's programs
    out.print(f"\n[bold]{robot.name}[/bold]")
    failed = False
    for role in [arm] if arm else list(Role):
        results = chain.examine(arms[role], on_usb, programs)
        show(f"{role.capitalize()}, {ABOUT[role]}", None, results)
        failed = failed or any(c.colour == "red" for c in results)
    out.print()
    if failed:
        raise typer.Exit(1)


def save_role(role: Role, robot: profile.Profile, plugged: list[registry.SerialDevice]) -> None:
    try:
        adapter = registry.choose_adapter(role, robot, plugged)
    except registry.AssignmentRefused as refused:
        out.print(f"[red]{ICON['red']} Not saved:[/] {refused.problem}", highlight=False)
        out.print(f"Next step: {refused.next_step}", highlight=False)
        raise typer.Exit(1)
    try:
        profile.save_usb_serial(ROOT / "profiles", robot_name(), role, adapter.serial)
    except ValueError as error:
        profile_problem(error)
    out.print(f"[green]{ICON['green']} Saved:[/] the {role} has the adapter with serial number {adapter.serial}", highlight=False)
    out.print(f"In profiles/{robot_name()}.yaml. See both arms with: make devices", highlight=False)


def show(title: str, adapter: registry.SerialDevice | None, layers: list[Check]) -> None:
    """One arm, line by line. A table would cut the port path in a narrow terminal."""
    out.print(f"\n[bold]{title}[/bold]")
    width = max(12, *(len(c.name) for c in layers))
    for c in layers:
        out.print(f"  {c.name:<{width}} {state(c)}  [dim]{c.evidence}[/]", soft_wrap=True, highlight=False)
        if c.next_step:
            out.print(f"  {'':<{width}} Next step: {c.next_step}", soft_wrap=True, highlight=False)
    if adapter and adapter.port:
        out.print(f"  {'Port':<{width}} {adapter.port}", soft_wrap=True, highlight=False)
