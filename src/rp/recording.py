"""Recording module: demonstrations into a LeRobot dataset, with LeRobot's own recording loop."""
from __future__ import annotations

import logging
import os
import shutil
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from rp import checks, session
from rp.live import FINISH, REDO, START, STOP, Live

if TYPE_CHECKING:
    from lerobot.datasets import LeRobotDataset
    from lerobot.robots.so_follower import SOFollower
    from lerobot.teleoperators.so_leader import SOLeader

# YOUR DECISION (slice 6): how long one demonstration may take, and how long you have to put the cube back.
EPISODE_SECONDS = 30
READY_SECONDS = 10
GLIDE = 2.0  # seconds in which the follower moves slowly to the pose of the leader
SETTLE = 0.5  # seconds more, so that it is really there when the recording begins
# Encoding while recording: about 0.3 s of waiting after an episode instead of 5.6 s (measured on this laptop, 2026-12-24).
# 90 pictures, 3 seconds, may wait for the encoder.
ENCODING = {"streaming_encoding": True, "encoder_threads": 2, "encoder_queue_maxsize": 90}


@dataclass(frozen=True)
class Episode:
    number: int  # the first one is 1; LeRobot itself starts at 0
    seconds: float
    frames: int
    fps: int  # frames per second that the dataset promises
    per_second: float
    repeated: int        # frames in which a camera had no new picture yet
    longest_wait: float  # seconds without a new picture
    lost: int            # pictures that did not get into the video


class Damaged(Exception):
    """The dataset on disk is not complete. The text says what was found."""


def folder(dataset: str) -> Path:
    from lerobot.utils.constants import HF_LEROBOT_HOME  # slow to import

    return HF_LEROBOT_HOME / dataset


def lengths(root: Path) -> list[float]:
    """Seconds of every episode on disk. Raises Damaged if an earlier recording was cut off."""
    import json

    import pyarrow.parquet as parquet

    info = root / "meta" / "info.json"
    if not info.exists():
        return []
    try:
        facts = json.loads(info.read_text())
        found: dict[int, int] = {}
        for file in sorted((root / "meta" / "episodes").rglob("*.parquet")):
            table = parquet.read_table(file, columns=["episode_index", "length"]).to_pydict()
            found.update(zip(table["episode_index"], table["length"]))
        rows = sum(parquet.read_metadata(file).num_rows for file in (root / "data").rglob("*.parquet"))
    except (OSError, ValueError, KeyError) as error:  # pyarrow's errors are ValueErrors
        raise Damaged(f"{root}: {str(error).splitlines()[0]}") from error
    if sorted(found) != list(range(facts["total_episodes"])):
        raise Damaged(f"{root}: {len(found)} of {facts['total_episodes']} episodes are complete")
    if rows != sum(found.values()):
        raise Damaged(f"{root}: {rows} rows of data, but the episodes have {sum(found.values())}")
    return [found[i] / facts["fps"] for i in sorted(found)]


def open_dataset(repo: str, root: Path, follower: SOFollower, fps: int, task: str) -> LeRobotDataset:
    """Continue the dataset, or start it. Raises ValueError if it was recorded with other settings, Damaged if it is broken."""
    import av
    import datasets
    from lerobot.common.control_utils import sanity_check_dataset_robot_compatibility
    from lerobot.datasets import LeRobotDataset

    os.environ.setdefault("SVT_LOG", "1")  # only errors: the video encoder writes 20 lines for every episode
    av.logging.set_libav_level(av.logging.ERROR)
    datasets.disable_progress_bars()
    features = _features(follower)
    if lengths(root):
        dataset = _continue(repo, root)
        try:
            sanity_check_dataset_robot_compatibility(dataset, follower, fps, features)
            if task not in dataset.meta.tasks.index:  # LeRobot does not look at this
                raise ValueError(f"it teaches “{dataset.meta.tasks.index[0]}”, not “{task}”")
        except ValueError:
            dataset.finalize()
            raise
        return dataset
    if root.exists():  # a session that never saved an episode; keep it, because we did not look at what is in it
        root.rename(root.with_name(f"{root.name}.unfinished-{time.strftime('%Y-%m-%d-%H%M%S')}"))
    return LeRobotDataset.create(repo, fps, root=root, robot_type=follower.robot_type, features=features, **ENCODING)


def _continue(repo: str, root: Path) -> LeRobotDataset:
    import datasets
    from lerobot.datasets import LeRobotDataset

    dataset = LeRobotDataset.resume(repo, root=root, **ENCODING)
    datasets.disable_progress_bars()  # LeRobot switches them on again when it reads a dataset
    return dataset


def record(leader: SOLeader, follower: SOFollower, dataset: LeRobotDataset, live: Live,
           task: str, episodes: int, seconds: float, ready: float) -> list[Episode]:
    """Get ready, record, save; again and again. Then both arms go limp. A demonstration that was cut off is not saved."""
    from lerobot.scripts import lerobot_record  # noqa: F401  (takes seconds, so now and not while the arm is under power)

    logging.getLogger("lerobot.utils.cycle_timer").setLevel(logging.ERROR)
    saved: list[Episode] = []
    ready = max(ready, GLIDE + SETTLE)
    # The parts one by one: LeRobot calls the follower "not connected" when only a camera is lost, and would keep the torque on.
    parts = (follower.bus, *follower.cameras.values(), leader)
    try:
        with session.released_at_the_end(*parts):
            leader.connect(calibrate=False)
            session.aim_at_own_pose(follower)
            follower.connect(calibrate=False)  # the torque comes on here
            while len(saved) < episodes:
                number = dataset.num_episodes + 1
                live.tell(phase="ready", limit=ready, episode=number, done=len(saved))
                if _loop(leader, follower, live, ready, task).button == STOP:
                    break
                live.tell(phase="recording", limit=seconds)
                take = _loop(leader, follower, live, seconds, task, dataset)
                if take.button in (STOP, REDO):
                    live.tell(phase="clearing", limit=None)  # about a second
                    dataset.clear_episode_buffer()
                    if take.button == STOP:
                        break
                    continue
                live.tell(phase="saving", limit=None)
                episode = take.report(number, _lost(dataset))
                if episode.lost:  # the video would no longer fit the movement
                    dataset.clear_episode_buffer()
                    raise TooSlow(f"{episode.lost} pictures of episode {number} did not get into the video, so it is not saved")
                with session.not_cut_off():
                    dataset.save_episode()
                    # LeRobot closes its files only here. Without it, a power cut would make the whole dataset unreadable.
                    dataset.finalize()
                    saved.append(episode)
                    dataset = _continue(dataset.repo_id, dataset.root)
                live.tell(saved=[{**asdict(e), "check": asdict(checks.episode(e))} for e in saved], done=len(saved))
    except KeyboardInterrupt:
        pass  # the normal way to stop early
    except TooSlow as error:
        error.saved = saved
        raise
    except Exception as error:
        raise Interrupted(saved, error) from error
    finally:  # the arms are limp already
        dataset.writer.cancel_pending_videos()  # of a demonstration that was cut off
        dataset.finalize()
        if dataset.num_episodes == 0:
            shutil.rmtree(dataset.root)  # we made it a moment ago, and it is empty
    return saved


class TooSlow(Exception):
    """The video encoder could not keep up. What was saved before is complete."""
    saved: list[Episode] = []


class Interrupted(Exception):
    """The session broke off. What was saved before is complete."""

    def __init__(self, saved: list[Episode], error: Exception) -> None:
        super().__init__(str(error).strip() or type(error).__name__)
        self.saved = saved


class _Watcher:
    """Watches one run of LeRobot's loop from inside, through the steps that LeRobot lets us add."""

    def __init__(self, follower: SOFollower, live: Live, glide: bool) -> None:
        self._follower, self._live, self._glide = follower, live, glide
        self.events = {"exit_early": False, "rerecord_episode": False, "stop_recording": False}
        self.button: str | None = None
        self._start: float | None = None
        self._from: dict[str, float] = {}
        self._now = 0.0
        self._last: dict[str, Any] = {}
        self._new_at: dict[str, float] = {}
        self._frames = self._repeated = 0
        self._longest = 0.0

    def seen(self, observation: dict) -> dict:
        """After every look at the arm and the cameras."""
        self._now = time.perf_counter()
        if self._start is None:
            self._start = self._now
            self._from = {k: v for k, v in observation.items() if k.endswith(".pos")}
        self._frames += 1
        pictures = {name: observation[name] for name in self._follower.cameras}
        new = {name for name, picture in pictures.items() if picture is not self._last.get(name)}
        self._repeated += len(new) < len(pictures)
        for name in new:
            self._new_at[name] = self._now
        self._longest = max([self._longest, *(self._now - at for at in self._new_at.values())])
        self._last = pictures
        self._live.show(pictures)
        return observation

    def wanted(self, both: tuple[dict, dict]) -> dict:
        """After the pose of the leader was read. Without a change it goes into the dataset."""
        pose, observation = both
        self._live.tell(joints=session.joints(self._follower, pose, observation))
        button = self._live.pressed()
        if button in ((START, STOP) if self._glide else (FINISH, REDO, STOP)):  # a late press of another phase does not count
            self.button = button
        # While the follower glides, Start waits: a demonstration starts only when the follower is at the leader.
        arrived = not self._glide or self._now - self._start >= GLIDE
        if self.button == STOP or (self.button and arrived):
            self.events["exit_early"] = True
        return pose

    def sent(self, both: tuple[dict, dict]) -> dict:
        pose, _ = both
        if not self._glide:
            return pose
        return session.between(self._from, pose, (self._now - self._start) / GLIDE)

    def report(self, number: int, lost: int) -> Episode:
        seconds = self._now - self._start
        return Episode(number, round(seconds, 1), self._frames, _fps(self._follower), (self._frames - 1) / seconds if seconds else 0,
                       self._repeated, self._longest, lost)


def _loop(leader: SOLeader, follower: SOFollower, live: Live, seconds: float, task: str, dataset: LeRobotDataset | None = None) -> _Watcher:
    """LeRobot's recording loop. Without a dataset the follower copies the leader and nothing is recorded."""
    from lerobot.scripts.lerobot_record import record_loop

    take = _Watcher(follower, live, glide=dataset is None)
    record_loop(robot=follower, events=take.events, fps=_fps(follower), teleop=leader, dataset=dataset, control_time_s=seconds, single_task=task,
                teleop_action_processor=take.wanted, robot_action_processor=take.sent, robot_observation_processor=take.seen)
    return take


def _fps(follower: SOFollower) -> int:
    return next(iter(follower.cameras.values())).fps


def _features(follower: SOFollower) -> dict:
    """The columns of the dataset, made as lerobot-record makes them."""
    from lerobot.datasets import aggregate_pipeline_dataset_features, create_initial_features
    from lerobot.processor import make_default_processors
    from lerobot.utils.feature_utils import combine_feature_dicts

    of_actions, _, of_observations = make_default_processors()
    return combine_feature_dicts(
        aggregate_pipeline_dataset_features(of_actions, create_initial_features(action=follower.action_features), use_videos=True),
        aggregate_pipeline_dataset_features(of_observations, create_initial_features(observation=follower.observation_features), use_videos=True))


def _lost(dataset: LeRobotDataset) -> int:
    """LeRobot only logs this, and would save a video that is shorter than the movement."""
    return sum(dataset.writer._streaming_encoder._dropped_frames.values())
