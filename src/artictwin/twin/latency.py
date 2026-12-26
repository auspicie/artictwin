"""Replay and render latency measurements."""

import time
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class LatencySummary:
    replay_error_ms: float
    replay_error_p95_ms: float
    frame_load_ms: float
    render_ms: float
    render_p95_ms: float
    samples: int


def percentile(values: list[float], percentile: float) -> float:
    if not 0 <= percentile <= 100:
        raise ValueError("percentile must be from zero to 100")
    if not values:
        raise ValueError("values must not be empty")
    return float(np.percentile(np.asarray(values, dtype=float), percentile))


def replay_latency(
    replay_clock_ms: list[float],
    wall_clock_ms: list[float],
) -> tuple[float, float]:
    if len(replay_clock_ms) != len(wall_clock_ms) or not replay_clock_ms:
        raise ValueError("clock lists must have the same non-zero length")
    error = np.asarray(replay_clock_ms) - np.asarray(wall_clock_ms)
    return float(np.mean(np.abs(error))), float(np.percentile(np.abs(error), 95))


def time_ms(function) -> tuple[object, float]:
    start = time.perf_counter()
    value = function()
    elapsed = (time.perf_counter() - start) * 1000
    return value, elapsed


def summarize_latency(
    replay_error_ms: list[float],
    frame_load_ms: list[float],
    render_ms: list[float],
) -> LatencySummary:
    if not replay_error_ms or not frame_load_ms or not render_ms:
        raise ValueError("latency samples must not be empty")
    return LatencySummary(
        replay_error_ms=float(np.mean(np.abs(replay_error_ms))),
        replay_error_p95_ms=float(np.percentile(np.abs(replay_error_ms), 95)),
        frame_load_ms=float(np.mean(frame_load_ms)),
        render_ms=float(np.mean(render_ms)),
        render_p95_ms=float(np.percentile(render_ms, 95)),
        samples=len(replay_error_ms),
    )
