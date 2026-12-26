"""Load and validate the Phase 4 environment settings."""

import math
from dataclasses import dataclass

import yaml

from artictwin.data.paths import CONFIGS


@dataclass(frozen=True)
class RingConfig:
    ring_length_m: float
    agent_count: int
    episode_steps: int
    step_s: float
    speed_limit_mps: float
    minimum_gap_m: float
    target_speed_mps: float
    svo_angle_deg: float
    seed: int

    def __post_init__(self) -> None:
        if self.ring_length_m <= 20:
            raise ValueError("ring_length_m must be greater than 20")
        if not 2 <= self.agent_count <= 4:
            raise ValueError("agent_count must be from 2 to 4")
        if self.episode_steps <= 0:
            raise ValueError("episode_steps must be positive")
        if self.step_s <= 0:
            raise ValueError("step_s must be positive")
        if self.speed_limit_mps <= 0:
            raise ValueError("speed_limit_mps must be positive")
        if self.minimum_gap_m <= 0:
            raise ValueError("minimum_gap_m must be positive")
        if not 0 <= self.svo_angle_deg <= 90:
            raise ValueError("svo_angle_deg must be between zero and 90")
        if not all(
            math.isfinite(v)
            for v in (
                self.ring_length_m,
                self.step_s,
                self.speed_limit_mps,
                self.minimum_gap_m,
                self.target_speed_mps,
                self.svo_angle_deg,
            )
        ):
            raise ValueError("all float settings must be finite")


def load_config() -> RingConfig:
    value = yaml.safe_load((CONFIGS / "marl.yaml").read_text(encoding="utf-8"))
    return RingConfig(
        ring_length_m=float(value["ring_length_m"]),
        agent_count=int(value["agent_count"]),
        episode_steps=int(value["episode_steps"]),
        step_s=float(value["step_s"]),
        speed_limit_mps=float(value["speed_limit_mps"]),
        minimum_gap_m=float(value["minimum_gap_m"]),
        target_speed_mps=float(value["target_speed_mps"]),
        svo_angle_deg=float(value["svo_angle_deg"]),
        seed=int(value["seed"]),
    )
