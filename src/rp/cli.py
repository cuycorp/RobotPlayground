"""The rp command. It only prints what the modules answer."""
from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console
from rich.table import Table

from rp import budget, calibration, checks, doctor as chain, live, profile, recording, registry, reservation, session, settings, specs as arm_specs
from rp.checks import Check
from rp.live import Live
from rp.profile import Role
from rp.reservation import reserve
from rp.settings import robot_name, tax

app = typer.Typer(no_args_is_help=True, add_completion=False, help="RobotPlayground: connect, record, train and show so100-fc.")
out = Console()
ROOT = settings.root()
ICON = checks.ICON
CLEAR_THE_TABLE = "Clear the table around the follower, and keep one hand near its power switch."


def state_folder() -> Path:
    return ROOT / "state"


def state(check: Check) -> str:
    style = "dim" if check.colour == "grey" else check.colour
    return f"[{style}]{checks.state(check)}[/]"


def load_robot() -> profile.Profile:
    try:
        return profile.load(ROOT / "profiles", robot_name())
    except ValueError as error:
        profile_problem(error)


def profile_problem(error: ValueError) -> NoReturn:
    out.print(f"[red]{ICON['red']} Problem in profiles/{robot_name()}.yaml[/]", highlight=False)
    out.print(profile.explain(error), markup=False, highlight=False)
    raise typer.Exit(1)


@app.callback()
def main() -> None:
    """Keeps 'rp status' a sub-command even while there are few commands."""


@app.command()
def status() -> None:
    """Credits, expected cost and missing keys."""
    robot = load_robot()
    out.print(f"\n[bold]{robot.name}[/bold]   Task: {robot.task.instruction}\n")

    results = checks.overview(robot, state_folder(), tax(), date.today())
    table = Table("Part", "State", "Evidence", "Your next step", box=None, pad_edge=False, padding=(0, 3, 0, 0))
    for c in results:
        table.add_row(c.name, state(c), c.evidence, c.next_step)
    out.print(table)

    gpu = budget.load(state_folder(), budget.GPU_FILE)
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
    budget.save_balance(state_folder(), dollars, date.today())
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
        show(role.title, arm.adapter, [boards[-1], checks.motors_not_checked(), checks.calibration_not_checked()])
    free_roles = [role for role, arm in arms.items() if not arm.usb_serial]
    for adapter in registry.without_role(robot, plugged):
        show("Adapter without a role", adapter, [checks.board_without_role(adapter, free_roles)])
    out.print()
    if any(b.colour == "red" for b in boards):
        raise typer.Exit(1)


@app.command()
def doctor(arm: Role | None = typer.Option(None, help="Check only this arm"),
           camera: str | None = typer.Option(None, help="Check only this camera, for example exterior")) -> None:
    """Find where the connection to an arm or a camera breaks. Reads only; nothing moves."""
    robot = load_robot()
    if camera is not None and camera not in robot.cameras:
        raise typer.BadParameter(f"The profile has no camera '{camera}'. It has: {', '.join(robot.cameras)}")
    everything = arm is None and camera is None
    out.print(f"\n[bold]{robot.name}[/bold]")
    failed = False
    for role in list(Role) if everything else [arm] if arm else []:
        results = chain.check_and_keep(robot, role, port_programs(), state_folder()).links
        show(role.title, None, results)
        failed = failed or any(c.colour == "red" for c in results)
    for name in list(robot.cameras) if everything else [camera] if camera else []:
        entry = chain.check_camera_and_keep(robot, name, os.environ.get("RP_PHONE"), state_folder())  # make fills it
        if entry is None and everything:
            continue  # an empty place is no problem
        results = entry.links if entry else [checks.camera_not_installed()]
        show(chain.title(name), None, results)
        failed = failed or any(c.colour == "red" for c in results)
    out.print()
    if failed:
        raise typer.Exit(1)


@app.command()
def specs() -> None:
    """What each arm is made of, and how far its joints can turn. Reads files only, so the arms can be unplugged."""
    robot = load_robot()
    try:
        arms = arm_specs.compare(robot)
    except arm_specs.WrongSpec as error:
        out.print(f"[red]{ICON['red']} {error.problem}[/]", highlight=False)
        out.print(str(error), markup=False, highlight=False)
        raise typer.Exit(1)
    except ValueError as error:
        profile_problem(error)
    out.print(f"\n[bold]{robot.name}[/bold]")
    for arm in arms:
        show(arm.role.title, None, [arm.calibration])
        table = Table("Joint", "This arm", "3D model", "State", "Technical name", box=None, pad_edge=False, padding=(0, 3, 0, 0))
        for limit in arm.limits:
            table.add_row(f"  {limit.number}. {limit.joint.name}", limit.check.value or "–", f"{limit.model}°", state(limit.check), limit.joint.motor)
        out.print(table)
        for limit in arm.limits:
            if limit.check.next_step:
                out.print(f"  {limit.joint.name}: {limit.check.next_step}", soft_wrap=True, highlight=False)
        out.print(f"  Made of: {', '.join(arm.spec.contents)}", soft_wrap=True, highlight=False)
    for name, spec in {arm.spec.name: arm.spec for arm in arms}.items():
        out.print(f"\n[bold]The servomotors of an {name}[/bold]")
        for fact in [*spec.facts, *spec.sensors]:
            out.print(f"  {fact.name:<14} {fact.value}  [dim]{fact.about}[/]", soft_wrap=True, highlight=False)
        out.print("\n[dim]Sources: " + "; ".join(spec.sources.values()) + "[/]", soft_wrap=True, highlight=False)
    out.print("[dim]The limits of the 3D model are approximate. No limit knows about the table.[/]\n")


@app.command()
def teleop(seconds: float = typer.Option(60, min=0.1, help="Stop by itself after this time")) -> None:
    """The follower copies the leader. Starts only if every check of both arms is green."""
    robot = load_robot()
    out.print(f"\n[bold]{robot.name}[/bold]")
    limit = robot.arms.follower.max_step_degrees
    with reserved_arms(), Live(state_folder(), "teleop", command=f"make teleop SECONDS={seconds:g}") as now:
        ready_to_move(robot, now, list(Role))
        leader, follower = session.build(robot, registry.locate(robot, registry.adapters()), calibration.files(robot))
        out.print(CLEAR_THE_TABLE)
        out.print(f"The follower copies the leader for {seconds:g} seconds. Step limit: {limit:g} degrees. To stop earlier: Ctrl-C", highlight=False)
        out.print("At the end the follower goes limp and drops, so finish in a resting pose.")
        try:
            report = session.teleoperate(leader, follower, seconds, now)
        except (OSError, RuntimeError) as error:
            end(now, checks.interrupted("Teleoperation", str(error).strip() or type(error).__name__))
        now.end(checks.moved(report.steps, report.seconds, report.limited, limit))
    out.print(f"\n[green]{ICON['green']} Stopped.[/] Both arms are limp now.", highlight=False)
    out.print(checks.moved(report.steps, report.seconds, report.limited, limit).evidence, highlight=False)


@app.command()
def record(episodes: int = typer.Option(5, min=1, help="How many demonstrations to add"),
           seconds: float = typer.Option(recording.EPISODE_SECONDS, min=0.1, help="Longest time of one demonstration"),
           ready: float = typer.Option(recording.READY_SECONDS, min=0, help="Time before each one, to put the cube back"),
           task: str | None = typer.Option(None, help="The task in one sentence. Without it: the task of the profile")) -> None:
    """Record demonstrations: you move the leader, the follower does the task, the camera looks."""
    robot = load_robot()
    dataset, sentence = robot.task.dataset, task or robot.task.instruction
    out.print(f"\n[bold]{robot.name}[/bold]   Task: {sentence}", highlight=False)
    out.print("Getting ready. LeRobot needs about 15 seconds to load.")
    installed = [name for name, camera in robot.cameras.items() if camera]
    with reserved_arms(), Live(state_folder(), "record", task=sentence, dataset=dataset, episodes=episodes, episode=None, done=0,
                               command=f"make record EPISODES={episodes} SECONDS={seconds:g} READY={ready:g}") as now:
        if not installed:
            refuse(now, checks.no_camera(profile_file()))
        with reserved_cameras(installed) as ours:
            ready_to_move(robot, now, list(Role), ours)
            root = recording.folder(dataset)
            if (disk := checks.disk(root)).colour != "green":
                refuse(now, disk)
            leader, follower = session.build(robot, registry.locate(robot, registry.adapters()), calibration.files(robot), with_cameras=True)
            try:
                target = recording.open_dataset(dataset, root, follower, robot.cameras[installed[0]].fps, sentence)
            except recording.Damaged as found:
                refuse(now, checks.dataset_damaged(found))
            except ValueError as difference:
                refuse(now, checks.dataset_differs(dataset, str(difference)))
            out.print(f"Saving to {dataset}. It has {target.num_episodes} demonstrations; this session adds {episodes}.", highlight=False)
            out.print(CLEAR_THE_TABLE)
            out.print("Keys: → start or finish, ← redo this one, Esc stop. You can also use the buttons on http://localhost:8000/session")
            out.print("At the end the follower goes limp and drops, so finish in a resting pose.\n")
            try:
                with keys(now), announced(now):
                    saved = recording.record(leader, follower, target, now, sentence, episodes, seconds, ready)
            except recording.TooSlow as problem:
                end(now, checks.too_slow(problem, len(problem.saved)))
            except recording.Interrupted as problem:
                end(now, checks.interrupted("Recording", problem, len(problem.saved)))
            end(now, checks.recorded(saved, episodes, dataset))


@app.command()
def replay(episode: int = typer.Argument(1, min=1, help="Which demonstration; the first one is 1"),
           yes: bool = typer.Option(False, "--yes", help="Do not ask before the arm moves")) -> None:
    """The follower repeats one recorded demonstration, alone."""
    robot = load_robot()
    dataset = robot.task.dataset
    out.print(f"\n[bold]{robot.name}[/bold]   Replay of episode {episode} of {dataset}", highlight=False)
    with reserved_arms(), Live(state_folder(), "replay", dataset=dataset, episode=episode, command=f"make replay EPISODE={episode}") as now:
        root = recording.folder(dataset)
        try:
            count = len(recording.lengths(root))
        except recording.Damaged as found:
            refuse(now, checks.dataset_damaged(found))
        if episode > count:
            refuse(now, checks.no_episode(episode, count))
        ready_to_move(robot, now, [Role.follower])
        movement = session.demonstration(dataset, root, episode)
        follower = session.build_one(robot, registry.locate(robot, registry.adapters())[Role.follower], calibration.files(robot))
        out.print("The follower moves alone. Clear the table around it, put the cube where it was, and keep a hand near the power switch.")
        out.print("To stop: Ctrl-C. At the end the follower goes limp and drops.")
        if not yes and not typer.confirm("Start?"):
            raise typer.Exit(1)
        try:
            result = session.replay(follower, movement, now)
        except (OSError, RuntimeError) as error:
            end(now, checks.interrupted("Replay", str(error).strip() or type(error).__name__))
        end(now, checks.replayed(episode, result.steps, result.of, result.worst))


def profile_file() -> str:
    return f"profiles/{robot_name()}.yaml"


def ready_to_move(robot: profile.Profile, now: Live, roles: list[Role], cameras: dict[str, bool] | None = None) -> None:
    """Stops here unless the step limit is set and every check of these arms and cameras is green."""
    if robot.arms.follower.max_step_degrees is None:
        refuse(now, checks.no_step_limit(profile_file()))
    results = {role.title: chain.examine(robot, role, port_programs(), ours=True) for role in roles}
    for name, ours in (cameras or {}).items():
        results[chain.title(name)] = chain.examine_camera(robot.cameras[name], os.environ.get("RP_PHONE"), ours)
    refuse_unless_green(results, now)
    out.print(f"\n[green]{ICON['green']} All checks passed[/]", highlight=False)


def refuse(now: Live, check: Check) -> NoReturn:
    now.end(check)
    out.print(f"\n[{check.colour}]{ICON[check.colour]} Not started: {check.word.lower()}[/]", highlight=False)
    out.print(check.evidence, markup=False, highlight=False)
    out.print(f"Next step: {check.next_step}", markup=False, highlight=False)
    raise typer.Exit(1)


def end(now: Live, check: Check) -> None:
    """The last words of a session. The arms are limp already."""
    now.end(check)
    out.print(f"\n{state(check)}  {check.evidence}", highlight=False)
    if check.next_step:
        out.print(f"Next step: {check.next_step}", markup=False, highlight=False)
    if check.colour == "red":
        raise typer.Exit(1)


@contextmanager
def keys(now: Live) -> Iterator[None]:
    """The same keys as lerobot-record. Without a keyboard (the app started us) nothing happens."""
    from lerobot.utils.keyboard_input import TerminalKeyListener

    def pressed(key: str) -> None:
        button = {"right": live.START if now.phase() == "ready" else live.FINISH, "left": live.REDO, "esc": live.STOP}.get(key)
        if button:
            now.press(button)

    listener = TerminalKeyListener(pressed)
    listener.start()
    try:
        yield
    finally:
        listener.stop()


@contextmanager
def announced(now: Live) -> Iterator[None]:
    """Prints every change of the phase. `now` calls it from the loop, so it must be quick."""
    def changed(facts: dict) -> None:
        for episode in facts["saved"][len(printed):]:
            printed.append(episode)
            check = Check(**episode["check"])
            out.print(f"  {state(check)}  {check.value}, {check.evidence}", soft_wrap=True, highlight=False)
            if check.next_step:
                out.print(f"    {check.next_step}", highlight=False)
        if facts["phase"] == "ready":
            out.print(f"Episode {facts['episode']} ({facts['done'] + 1} of {facts['episodes']}): get ready, {facts['limit']:g} seconds. → starts now", highlight=False)
        if facts["phase"] == "recording":
            out.print(f"  [bold]Recording[/bold], up to {facts['limit']:g} seconds. → finish, ← redo", highlight=False)

    printed: list[dict] = []
    now.when_it_changes = changed
    try:
        yield
    finally:
        now.when_it_changes = None


@app.command()
def calibrate(role: Role) -> None:
    """Record the ruler of one arm: hold it in the middle, then move each joint to both ends."""
    robot = load_robot()
    out.print(f"\n[bold]{robot.name}[/bold]")
    with reserved_arms():
        results = chain.examine(robot, role, port_programs(), ours=True)
        refuse_unless_green({role.title: results[:-1]})  # the last check is the calibration itself

        files = calibration.files(robot)
        arm = session.build_one(robot, registry.locate(robot, registry.adapters())[role], files)
        out.print(f"\nCalibrating the {role}. The arm goes limp: hold it. Nothing moves by itself.", highlight=False)
        try:
            session.calibrate(arm, files[role])
        except KeyboardInterrupt:
            not_calibrated(role, "you stopped it")
        except ValueError as error:  # LeRobot: a joint was not moved
            not_calibrated(role, str(error))
        except (OSError, RuntimeError) as error:
            connection_lost(error)
    out.print(f"\n[green]{ICON['green']} Saved:[/] {files[role]}", soft_wrap=True, highlight=False)
    out.print("Next step: make doctor", highlight=False)


def refuse_unless_green(results: dict[str, list[Check]], now: Live | None = None) -> None:
    stopped = {title: layers for title, layers in results.items() if any(c.colour != "green" for c in layers)}
    if not stopped:
        return
    if now:
        title, layers = next(iter(stopped.items()))
        problem = checks.first_problem(layers)
        now.end(replace(problem, name=title, evidence=f"{problem.name}: {problem.evidence}"))
    for title, layers in stopped.items():
        show(title, None, layers)
    out.print(f"\n[red]{ICON['red']} Not started.[/] Nothing moved. Follow the next step above, then try again.", highlight=False)
    raise typer.Exit(1)


def connection_lost(error: Exception) -> NoReturn:
    check = checks.interrupted("Calibration", str(error).strip() or type(error).__name__)
    out.print(f"\n{state(check)}", highlight=False)
    out.print(check.evidence, markup=False, highlight=False)
    out.print(f"Next step: {check.next_step}", highlight=False)
    raise typer.Exit(1)


def not_calibrated(role: Role, reason: str) -> NoReturn:
    out.print(f"\n[yellow]{ICON['yellow']} Not finished:[/] {reason}", highlight=False)
    out.print(f"The motors may hold half of a new calibration. Next step: make calibrate ROLE={role}", highlight=False)
    raise typer.Exit(1)


@app.command()
def serve() -> None:
    """The app in your browser, on http://localhost:8000."""
    import uvicorn

    from rp import web

    # 0.0.0.0 is inside the container. compose.yaml opens the port only for this laptop.
    uvicorn.run(web.create_app(ROOT), host="0.0.0.0", port=8000, access_log=False)


def port_programs() -> str | None:
    return os.environ.get("RP_PORT_PROGRAMS")  # make fills it: the container cannot see the laptop's programs


@contextmanager
def reserved_arms() -> Iterator[None]:
    """No other rp command, and not the app, may talk to the motors in the meantime."""
    with reserve(state_folder()) as ours:
        if not ours:
            out.print(f"\n[red]{ICON['red']} Not started: another rp command uses the arms[/]", highlight=False)
            out.print("Next step: wait until it ends, or stop it with Ctrl-C. Then try again", highlight=False)
            raise typer.Exit(1)
        yield


@contextmanager
def reserved_cameras(names: list[str]) -> Iterator[dict[str, bool]]:
    """For each camera: is it ours? The app lets go of it when we ask."""
    if not names:
        yield {}
        return
    with reserve(state_folder(), reservation.camera(names[0])) as ours, reserved_cameras(names[1:]) as others:
        yield {names[0]: ours, **others}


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
    text = checks.report(title, layers, strong=lambda s: f"[bold]{s}[/]", faint=lambda s: f"[dim]{s}[/]", state=state)
    out.print(f"\n{text}", soft_wrap=True, highlight=False)
    width = max(12, *(len(c.name) for c in layers))
    if adapter and adapter.port:
        out.print(f"  {'Port':<{width}} {adapter.port}", soft_wrap=True, highlight=False)
