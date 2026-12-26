"""Deterministic replay clock and openDD frame source."""

import time
from dataclasses import dataclass

import pandas as pd
import yaml

from artictwin.data.paths import CONFIGS, INTERIM


@dataclass(frozen=True)
class ReplayConfig:
    site: str
    recording: str
    playback_speed: float
    frame_skip: int
    target_timestamp_error_ms: float
    map_limit_m: float

    def __post_init__(self) -> None:
        if self.playback_speed <= 0:
            raise ValueError("playback_speed must be positive")
        if self.frame_skip <= 0:
            raise ValueError("frame_skip must be positive")
        if self.target_timestamp_error_ms < 0:
            raise ValueError("target_timestamp_error_ms must not be negative")


def load_replay_config() -> ReplayConfig:
    value = yaml.safe_load((CONFIGS / "twin.yaml").read_text(encoding="utf-8"))
    return ReplayConfig(**value)


class ReplayController:
    """Maps replayed timestamps to wall-clock time without an external service."""

    def __init__(self, start_s: float, end_s: float, playback_speed: float = 1.0):
        if end_s <= start_s:
            raise ValueError("end_s must be greater than start_s")
        if playback_speed <= 0:
            raise ValueError("playback_speed must be positive")
        self.start_s = float(start_s)
        self.end_s = float(end_s)
        self.playback_speed = float(playback_speed)
        self.replay_s = self.start_s
        self.playing = False
        self.wall_start = 0.0
        self.replay_start = self.start_s

    def play(self) -> None:
        self.playing = True
        self.wall_start = time.perf_counter()
        self.replay_start = self.replay_s

    def pause(self) -> float:
        self.replay_s = self.timestamp()
        self.playing = False
        return self.replay_s

    def reset(self) -> None:
        self.replay_s = self.start_s
        self.replay_start = self.start_s
        self.wall_start = time.perf_counter()
        self.playing = False

    def timestamp(self) -> float:
        if not self.playing:
            return min(self.end_s, max(self.start_s, self.replay_s))
        elapsed = time.perf_counter() - self.wall_start
        replay = self.replay_start + elapsed * self.playback_speed
        if replay >= self.end_s:
            self.replay_s = self.end_s
            self.playing = False
            return self.end_s
        self.replay_s = replay
        return replay

    def set_playback_speed(self, playback_speed: float) -> None:
        if playback_speed <= 0:
            raise ValueError("playback_speed must be positive")
        current = self.timestamp()
        self.replay_s = current
        self.playback_speed = playback_speed
        self.wall_start = time.perf_counter()
        self.replay_start = current


def load_replay_frames(config: ReplayConfig) -> pd.DataFrame:
    """Load a recording from the cleaned openDD snapshot."""
    for site in (config.site,):
        path = INTERIM / f"{site}_checked.parquet"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. Run `uv run artictwin-data all` first.",
            )
        frame = pd.read_parquet(
            path,
            columns=["recording", "time_s", "track_id", "x_m", "y_m", "speed_mps", "heading_rad", "group"],
        )
        frame = frame[frame["recording"].astype(str) == config.recording]
        if frame.empty:
            raise ValueError(f"recording {config.recording} not found")
        return frame
    raise AssertionError("unreachable")


def frame_at(frames: pd.DataFrame, replay_s: float) -> pd.DataFrame:
    if frames.empty:
        return frames
    closest = frames.assign(distance=(frames["time_s"] - replay_s).abs())
    closest_time = closest.loc[closest["distance"].idxmin(), "time_s"]
    result = closest[closest["time_s"] == closest_time].copy()
    return result.drop(columns="distance")


def replay_metrics(frames: pd.DataFrame, replay_s: float) -> dict:
    current = frame_at(frames, replay_s)
    if current.empty:
        return {
            "timestamp_s": replay_s,
            "vehicle_count": 0,
            "mean_speed_mps": 0.0,
            "frame_timestamp_error_s": 0.0,
        }
    return {
        "timestamp_s": replay_s,
        "vehicle_count": len(current),
        "mean_speed_mps": float(current["speed_mps"].mean()),
        "frame_timestamp_error_s": float(abs(current["time_s"].min() - replay_s)),
    }
