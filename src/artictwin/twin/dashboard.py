"""Pure data helpers for the replay dashboard."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DashboardSnapshot:
    replay_s: float
    vehicle_count: int
    mean_speed_mps: float
    mean_gap_m: float
    timestamp_error_ms: float


def snapshot(frames: pd.DataFrame, replay_s: float) -> DashboardSnapshot:
    if replay_s < 0:
        raise ValueError("replay_s must not be negative")
    if frames.empty:
        return DashboardSnapshot(replay_s, 0, 0.0, 0.0, replay_s * 1000)
    target = float(
        np.asarray(frames["time_s"], dtype=float)[np.abs(frames["time_s"].to_numpy() - replay_s).argmin()]
    )
    current = frames[frames["time_s"] == target]
    positions = current["x_m"].to_numpy() if "x_m" in current else np.array([])
    gaps = []
    if len(positions) > 1:
        order = np.argsort(positions)
        positions = positions[order]
        gaps = [
            float(positions[(i + 1) % len(positions)] - positions[i])
            for i in range(len(positions))
            if i + 1 < len(positions)
        ]
    mean_gap = float(np.mean(gaps)) if gaps else 0.0
    return DashboardSnapshot(
        replay_s=replay_s,
        vehicle_count=len(current),
        mean_speed_mps=float(current["speed_mps"].mean()),
        mean_gap_m=mean_gap,
        timestamp_error_ms=float(abs(target - replay_s) * 1000),
    )
