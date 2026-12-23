"""Cameras module: opens a camera with LeRobot, exactly as recording does, and measures what it gives."""
from __future__ import annotations

import errno
import os
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import TYPE_CHECKING

from rp.motors import open_error  # noqa: F401  (a camera is opened like a port; used as cameras.open_error)
from rp.profile import Camera

if TYPE_CHECKING:
    from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig
    from numpy import ndarray

SILENCE = 1.0  # seconds without a picture before we say that it stopped
OLD_PICTURES = 0.2  # seconds in which the driver may still hand out pictures from before
WARM_UP = 0.5  # seconds at the start that do not count: the first pictures come irregularly
WINDOW = 2.0   # seconds that are measured
clock = time.monotonic


class Reason(Enum):
    silent = auto()    # no program puts pictures into the virtual camera
    busy = auto()      # another program reads it
    settings = auto()  # it does not accept the size or speed of the profile
    stopped = auto()   # it opened, but no picture comes


class Failed(Exception):
    """There is no picture. Says why, with the words of LeRobot as evidence."""

    def __init__(self, reason: Reason, evidence: object) -> None:
        super().__init__(str(evidence))
        self.reason = reason


@dataclass(frozen=True)
class Look:
    """What the camera gave in the last seconds."""
    width: int
    height: int
    per_second: float
    longest_wait: float  # seconds between two pictures
    brightness: float    # 0 = black, 255 = white
    frozen: bool         # always exactly the same picture; a real camera never gives that


class Reading:
    """An open camera. Every call of next() gives a new picture."""

    def __init__(self, source: OpenCVCamera) -> None:
        self._source = source
        self._since = clock() + WARM_UP
        self._times: deque[float] = deque()
        self._last: ndarray | None = None
        self._changed = self._since  # when the picture last changed

    def next(self) -> ndarray:
        try:
            picture = self._source.async_read(timeout_ms=SILENCE * 1000)
        except (OSError, RuntimeError) as error:  # TimeoutError and ConnectionError are OSErrors
            raise Failed(Reason.stopped, error) from error
        now = clock()
        sample = picture[::8, ::8]
        if self._last is None or (sample != self._last).any():
            self._changed = now
        self._last = sample.copy()
        if now >= self._since:
            self._times.append(now)
        while self._times and self._times[0] < now - WINDOW:
            self._times.popleft()
        return picture

    def look(self, picture: ndarray) -> Look | None:
        """None while there are too few pictures to measure the speed."""
        times = list(self._times)
        if len(times) < 2 or clock() - self._since < WINDOW / 2:
            return None
        waits = [later - earlier for earlier, later in zip(times, times[1:])]
        height, width = picture.shape[:2]
        return Look(width, height, len(waits) / sum(waits), max(waits), float(picture[::8, ::8].mean()),
                    frozen=clock() - self._changed > WINDOW / 2)


@contextmanager
def opened(camera: Camera) -> Iterator[Reading]:
    if reason := not_ready(camera.device):
        raise Failed(reason, f"read {camera.device} for {SILENCE:g} second")
    try:
        source = connect(camera)
    except ConnectionError as error:
        raise Failed(Reason.busy, error) from error
    except RuntimeError as error:
        raise Failed(Reason.settings, error) from error
    try:
        yield Reading(source)
    finally:
        try:
            source.disconnect()
        except ConnectionError:
            pass  # it was already closed


def measure(camera: Camera) -> Look:
    """Read the camera for a moment."""
    with opened(camera) as reading:
        end = clock() + WARM_UP + WINDOW
        while clock() < end:
            picture = reading.next()
        look = reading.look(picture)
    if look is None:
        raise Failed(Reason.stopped, f"fewer than 2 pictures in {WINDOW:g} seconds")
    return look


def config(camera: Camera) -> OpenCVCameraConfig:
    """LeRobot's settings for a camera of the profile."""
    from lerobot.cameras.opencv import OpenCVCameraConfig  # slow to import

    return OpenCVCameraConfig(Path(camera.device), fps=camera.fps, width=camera.width, height=camera.height)


def connect(camera: Camera) -> OpenCVCamera:
    # OpenCV waits 10 seconds for a picture that does not come. It reads this before its first camera.
    os.environ.setdefault("OPENCV_VIDEOIO_V4L_SELECT_TIMEOUT", "1")
    from lerobot.cameras.opencv import OpenCVCamera

    source = OpenCVCamera(config(camera))
    source.connect(warmup=False)
    return source


def not_ready(device: str) -> Reason | None:
    """Look for a new picture in a virtual camera, without waiting for longer than SILENCE. None if one came.

    Opening a virtual camera into which nobody puts pictures never ends. The driver cannot tell us: DroidCam sets its
    option keep_format, and from then on it always says that pictures arrive.
    """
    if not Path("/sys/class/video4linux", Path(device).name, "state").exists():
        return None  # a real camera makes its own pictures
    file = os.open(device, os.O_RDONLY | os.O_NONBLOCK)
    try:
        start = time.monotonic()
        while (passed := time.monotonic() - start) < SILENCE:
            try:
                os.read(file, 1)
            except BlockingIOError:  # nothing new yet
                time.sleep(0.02)
            except OSError as error:
                return Reason.busy if error.errno == errno.EBUSY else Reason.silent
            else:
                if passed > OLD_PICTURES:
                    return None
        return Reason.silent
    finally:
        os.close(file)


def jpeg(picture: ndarray) -> bytes:
    import cv2

    return cv2.imencode(".jpg", cv2.cvtColor(picture, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
