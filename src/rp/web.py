"""Web module: the modules' answers as JSON, and the screens. It has no robot logic of its own."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from rp import budget, checks, doctor, history, live, profile, recording, registry, specs
from rp.checks import Check
from rp.launcher import Launcher
from rp.profile import Role
from rp.registry import SerialDevice
from rp.settings import robot_name, tax
from rp.watch import ArmNow, CameraNow, CameraWatch, Watch, port_programs

SCREENS = Path(os.environ.get("RP_SCREENS", "/app/screens"))  # built from frontend/ by the Dockerfile


class WrongProfile(Exception):
    """The profile file cannot be used. The text says where and why."""


class Wish(BaseModel):
    """What the Session screen asks for. It becomes the same rp command that a user would type."""
    model_config = ConfigDict(extra="forbid")
    kind: Literal["teleop", "record", "replay"]
    seconds: float = Field(recording.EPISODE_SECONDS, ge=1, le=600)
    ready: float = Field(recording.READY_SECONDS, ge=0, le=300)
    episodes: int = Field(5, ge=1, le=100)
    episode: int = Field(1, ge=1)

    def arguments(self) -> list[str]:
        if self.kind == "replay":
            return ["replay", str(self.episode), "--yes"]  # the screen asked already
        seconds = ["--seconds", f"{self.seconds:g}"]
        if self.kind == "teleop":
            return ["teleop", *seconds]
        return ["record", "--episodes", str(self.episodes), *seconds, "--ready", f"{self.ready:g}"]


def create_app(root: Path) -> FastAPI:
    state = root / "state"
    launcher = Launcher(state)

    @asynccontextmanager
    async def until_the_end(_: FastAPI):
        yield
        launcher.close()  # the arms go limp before the container ends

    app = FastAPI(title="RobotPlayground", docs_url=None, redoc_url=None, openapi_url=None, lifespan=until_the_end)
    # Another web page in the same browser can also send requests to localhost. These two refuse it.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.middleware("http")(_only_our_own_page)
    watch, camera_watch = Watch(state), CameraWatch(state)

    def robot() -> profile.Profile:
        try:
            return profile.load(root / "profiles", robot_name())
        except ValueError as error:
            raise WrongProfile(profile.explain(error)) from error

    @app.exception_handler(WrongProfile)
    def wrong_profile(_: Request, error: WrongProfile) -> JSONResponse:
        return JSONResponse({"problem": f"Problem in profiles/{robot_name()}.yaml", "detail": str(error)}, 500)

    @app.exception_handler(specs.WrongSpec)
    def wrong_spec(_: Request, error: specs.WrongSpec) -> JSONResponse:
        return JSONResponse({"problem": error.problem, "detail": str(error)}, 500)

    @app.get("/api/devices")
    def devices() -> dict:
        now = robot()
        return {"robot": now.name, "arms": [_arm(a) for a in board_order(watch.arms(now))],
                "cameras": [_camera(c) for c in camera_watch.cameras(now)], "others": _others(now)}

    @app.post("/api/cameras/{name}/connect", status_code=202)
    def connect(name: str) -> None:
        cameras = robot().cameras
        if name not in cameras:
            raise HTTPException(404)
        if not camera_watch.connect(cameras[name]):
            raise HTTPException(409, "Only a phone can be connected, and only while the app runs with: make app")

    @app.get("/api/cameras/{name}/picture")
    def picture(name: str) -> Response:
        """The newest picture. The screen asks again and again, so no connection stays open when the app stops."""
        jpeg = live.picture(state, name) or camera_watch.picture(name)  # a recording has the camera for itself
        if jpeg is None:
            raise HTTPException(404, "There is no picture now")
        # Your room is private: no copy is kept, and another web page cannot show it.
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin"})

    @app.get("/api/session")
    def session() -> dict:
        """What runs now, how the last one ended, and what can be replayed."""
        now = robot()
        news = live.read(state)
        running = news if news and news["phase"] != live.ENDED else None
        return {"task": now.task.instruction, "dataset": now.task.dataset, "starting": launcher.starting(), "running": running,
                "result": None if launcher.starting() or running else launcher.problem() or (news and news["result"]),
                "saved": news["saved"] if news else [], "disk": asdict(checks.disk(recording.folder(now.task.dataset))),
                **_episodes(now.task.dataset, bool(running)), "defaults": {"episode_seconds": recording.EPISODE_SECONDS, "ready_seconds": recording.READY_SECONDS}}

    @app.post("/api/session", status_code=202)
    def start(wish: Wish) -> None:
        if port_programs(state) is None:  # otherwise another program may be moving the arm
            raise HTTPException(409, "The laptop is not searched for programs that use the arms. Start the app with: make app")
        if not launcher.start(wish.arguments()):
            raise HTTPException(409, "A session runs already. Stop it first")

    @app.post("/api/session/{button}", status_code=202)
    def press(button: Literal["start", "finish", "redo", "stop"]) -> None:
        if not live.press(state, button):
            raise HTTPException(409, "No session runs now")

    @app.post("/api/check/{role}", status_code=202)
    def check(role: Role) -> None:
        watch.check(robot(), role)

    @app.get("/api/status")
    def status() -> dict:
        now = robot()
        return {"robot": now.name, "task": now.task.instruction,
                "checks": [asdict(c) for c in checks.overview(now, state, tax(), date.today())],
                "balance": budget.load(state, budget.BALANCE_FILE), "costs": _costs(state)}

    @app.get("/api/specs")
    def arm_specs() -> dict:
        now = robot()
        try:
            return {"arms": [_specs(arm) for arm in specs.compare(now)]}
        except ValueError as error:
            raise WrongProfile(profile.explain(error)) from error

    @app.get("/api/history")
    def earlier() -> list[dict]:
        return [_entry(e) for e in history.latest(state, 30)]

    @app.get("/api/{unknown:path}")
    def no_such_address(unknown: str) -> None:
        raise HTTPException(404)

    if (SCREENS / "assets").exists():
        app.mount("/assets", StaticFiles(directory=SCREENS / "assets"))

    @app.get("/{tab:path}", response_model=None)
    def screens(tab: str) -> FileResponse | PlainTextResponse:
        """Every tab is the same page; the browser picks the screen from the address."""
        page = SCREENS / "index.html"
        if not page.exists():
            return PlainTextResponse("The screens are not built yet. Run: make build", 503)
        return FileResponse(page, headers={"Cache-Control": "no-cache"})

    return app


def board_order(arms: list[ArmNow]) -> list[ArmNow]:
    """In which order do the arm boards appear on the Devices screen?"""
    # YOUR DECISION (slice 4). Now: always the leader first, so a board never changes its place.
    # Another choice: the arm that needs you comes first, for example
    #   urgent = ["yellow", "red", "grey", "green"]
    #   return sorted(arms, key=lambda arm: urgent.index(arm.state.colour))
    return arms


async def _only_our_own_page(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method != "GET" and origin and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse({"problem": "This request came from another web page"}, 403)
    return await call_next(request)


def _arm(arm: ArmNow) -> dict:
    return {"role": arm.role, "usb_serial": arm.usb_serial, "adapter": arm.adapter and asdict(arm.adapter), "board": asdict(arm.board),
            "state": asdict(arm.state), "checking": arm.checking, "last": arm.last and _entry(arm.last), "layers": _layers(arm)}


def _layers(arm: ArmNow) -> dict:
    """The rows of the board on the Devices screen. A result only counts while the arm is plugged in."""
    links = {c.name: c for c in arm.last.links} if arm.last and arm.board.colour == "green" else {}
    port, motors, calibration = (asdict(links.get(name) or checks.not_checked(name)) for name in doctor.LINKS[-3:])
    return {"port": port, "motors": motors, "calibration": calibration}


def _specs(arm: specs.ArmSpecs) -> dict:
    limits = [{"number": limit.number, **limit.joint.model_dump(include={"motor", "name", "moves"}), "model": limit.model, "ends": limit.joint.model,
               "measured": limit.measured, "check": asdict(limit.check)} for limit in arm.limits]
    return {"role": arm.role, "type": arm.type, "spec": arm.spec.model_dump(exclude={"joints"}), "calibration": asdict(arm.calibration), "limits": limits}


def _camera(now: CameraNow) -> dict:
    return {"name": now.name, "title": doctor.title(now.name), "source": now.camera and now.camera.source,
            "device": now.camera and now.camera.device, "command": doctor.command(now.name), "state": asdict(now.state), "has_picture": now.has_picture, "can_connect": now.can_connect}


def _entry(entry: history.Entry) -> dict:
    return {"id": entry.id, "at": entry.at, "title": doctor.title(entry.part), "part": entry.part, "links": [asdict(c) for c in entry.links], "result": asdict(checks.result(entry.links)),
            "command": doctor.command(entry.part), "text": checks.report(doctor.title(entry.part), entry.links)}


def _episodes(dataset: str, running: bool) -> dict:
    """The demonstrations on disk. While one is recorded the files are open and cannot be read."""
    if running:
        return {"episodes": None, "problem": None}
    try:
        return {"episodes": [round(seconds, 1) for seconds in recording.lengths(recording.folder(dataset))], "problem": None}
    except recording.Damaged as found:
        return {"episodes": [], "problem": asdict(checks.dataset_damaged(found))}


def _others(robot: profile.Profile) -> list[dict]:
    """Plugged in, but not an arm of this robot. A phone's serial number is private, so it is not sent."""
    plugged = registry.serial_devices()
    boards = [d for d in plugged if d.usb_id == registry.ADAPTER_USB_ID]
    free_roles = [role for role in Role if not robot.arms.of(role).usb_serial]
    unknown = [_other("Adapter without a role", d, checks.board_without_role(d, free_roles)) for d in registry.without_role(robot, boards)]
    return unknown + [_other("Other USB device", d, checks.not_an_arm(d)) for d in plugged if d not in boards]


def _other(name: str, device: SerialDevice, check: Check) -> dict:
    return {"name": name, "tty": device.tty, "usb_id": device.usb_id, "state": asdict(check)}


def _costs(state: Path) -> dict | None:
    gpu = budget.load(state, budget.GPU_FILE)
    if not gpu:
        return None
    price = gpu["usd_per_hour"]
    steps = [(step.name, *budget.cost(step, price, tax())) for step in budget.CUBE_TASK]
    low, high = budget.total(price, tax())
    return {"steps": [{"name": name, "low": a, "high": b} for name, a, b in steps], "low": low, "high": high,
            "gpu": gpu["gpu"], "provider": gpu["provider"], "usd_per_hour": price, "tax_percent": tax()}
