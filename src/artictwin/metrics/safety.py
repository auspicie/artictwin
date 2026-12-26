"""Safety and efficiency metrics for the Phase 4 ring environment."""

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class EpisodeMetrics:
    steps_completed: int
    collisions: int
    mean_speed_mps: float
    mean_gap_m: float
    mean_reward: float
    completed: bool


def headway_and_following_time(
    positions_m: np.ndarray,
    speeds_mps: np.ndarray,
    ring_length_m: float,
) -> tuple[float, float]:
    """Compute mean cyclic spatial gap and following time for one snapshot."""
    if positions_m.shape != speeds_mps.shape:
        raise ValueError("positions and speeds must have the same shape")
    if ring_length_m <= 0:
        raise ValueError("ring length must be positive")
    if len(positions_m) == 0:
        return 0.0, 0.0

    order = np.argsort(positions_m)
    positions = positions_m[order]
    gaps = []
    for i, position in enumerate(positions):
        next_position = positions[(i + 1) % len(positions)]
        gaps.append((next_position - position) % ring_length_m)
    mean_gap = float(np.mean(gaps))
    mean_speed = float(np.mean(speeds_mps))
    following_time = mean_gap / mean_speed if mean_speed > 0 else math.inf
    return mean_gap, following_time


def collision_rate(collisions: int, steps: int) -> float:
    if steps <= 0:
        raise ValueError("steps must be positive")
    return collisions / steps


def time_to_conflict(
    own_gap_m: float,
    relative_speed_mps: float,
) -> float:
    """Simple TTC: gap / closing speed. Infinity means no closing speed."""
    if own_gap_m < 0:
        raise ValueError("own_gap_m must not be negative")
    if relative_speed_mps <= 0:
        return math.inf
    return own_gap_m / relative_speed_mps


def episode_metrics(
    step_count: int,
    collision_count: int,
    speeds_mps: np.ndarray,
    gaps_m: np.ndarray,
    reward: float,
) -> EpisodeMetrics:
    if step_count <= 0:
        raise ValueError("step_count must be positive")
    if collision_count < 0:
        raise ValueError("collision_count must not be negative")
    if speeds_mps.size == 0:
        raise ValueError("speeds_mps must not be empty")
    if gaps_m.size == 0:
        raise ValueError("gaps_m must not be empty")
    if not math.isfinite(reward):
        raise ValueError("reward must be finite")
    return EpisodeMetrics(
        steps_completed=step_count,
        collisions=collision_count,
        mean_speed_mps=float(np.mean(speeds_mps)),
        mean_gap_m=float(np.mean(gaps_m)),
        mean_reward=float(reward),
        completed=step_count >= 300,
    )
