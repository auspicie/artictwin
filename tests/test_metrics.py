import math

import numpy as np
import pytest

from artictwin.metrics import (
    collision_rate,
    episode_metrics,
    headway_and_following_time,
    time_to_conflict,
)


def test_headway_and_following_time_are_cyclic():
    mean_gap, following_time = headway_and_following_time(
        np.array([0.0, 30.0, 60.0, 90.0]),
        np.array([10.0, 10.0, 10.0, 10.0]),
        120.0,
    )
    assert mean_gap == pytest.approx(30.0)
    assert following_time == pytest.approx(3.0)


def test_bad_headway_input_is_rejected():
    with pytest.raises(ValueError, match="same shape"):
        headway_and_following_time(np.array([0.0]), np.array([1.0, 2.0]), 120)
    with pytest.raises(ValueError, match="positive"):
        headway_and_following_time(np.array([0.0]), np.array([1.0]), 0)


def test_collision_rate_is_a_fraction():
    assert collision_rate(3, 100) == pytest.approx(0.03)
    with pytest.raises(ValueError, match="steps"):
        collision_rate(3, 0)


def test_ttc_is_gap_over_closing_speed():
    assert time_to_conflict(10.0, 5.0) == pytest.approx(2.0)
    assert time_to_conflict(10.0, 0.0) == math.inf
    assert time_to_conflict(10.0, -1.0) == math.inf
    with pytest.raises(ValueError, match="negative"):
        time_to_conflict(-1.0, 5.0)


def test_episode_metrics_are_bounded_and_complete():
    result = episode_metrics(
        300,
        3,
        np.array([7.0, 8.0]),
        np.array([5.0, 10.0]),
        12.3,
    )
    assert result.completed
    assert result.mean_speed_mps == pytest.approx(7.5)
    assert result.mean_gap_m == pytest.approx(7.5)
    assert result.collisions == 3
    assert result.mean_reward == pytest.approx(12.3)


def test_bad_episode_metrics_are_rejected():
    with pytest.raises(ValueError, match="step_count"):
        episode_metrics(0, 0, np.array([1.0]), np.array([1.0]), 1)
