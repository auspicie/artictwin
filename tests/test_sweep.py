import math

import pytest

from artictwin.vehicle import (
    TractorTrailerConfig,
    TractorTrailerState,
    advance,
    simulate_maneuver,
    swept_envelope,
)
from artictwin.vehicle.kinematics import steady_turn_radius

CONFIG = TractorTrailerConfig()


def test_straight_maneuver_adds_one_point_per_step():
    points = simulate_maneuver(speed_mps=5.0, steering_rad=0.0, duration_s=1.0, dt_s=0.1, config=CONFIG)
    assert len(points) == 12
    assert points[-1].state.x_m == pytest.approx(5.0, abs=1e-6)
    assert points[-1].state.trailer_heading_rad == pytest.approx(0.0, abs=1e-9)


def test_left_and_right_turn_have_opposite_trailer_lag():
    left = simulate_maneuver(5.0, math.radians(20), 2.0, 0.05, CONFIG)
    right = simulate_maneuver(5.0, math.radians(-20), 2.0, 0.05, CONFIG)
    left_lag = left[-1].state.trailer_heading_rad - left[-1].state.tractor_heading_rad
    right_lag = right[-1].state.trailer_heading_rad - right[-1].state.tractor_heading_rad
    assert left_lag < 0
    assert right_lag > 0


def test_steady_turn_radius_matches_the_exact_formula():
    steering = math.radians(20)
    assert steady_turn_radius(5.0, steering, CONFIG) == pytest.approx(
        CONFIG.tractor_wheelbase_m / math.tan(steering),
        abs=1e-9,
    )
    assert steady_turn_radius(20.0, steering, CONFIG) == steady_turn_radius(5.0, steering, CONFIG)


def test_straight_turn_has_infinite_exact_radius():
    assert steady_turn_radius(5.0, 0.0, CONFIG) == math.inf


def test_sweep_summary_has_a_radius_and_angle():
    points = simulate_maneuver(5.0, math.radians(20), 5.0, 0.1, CONFIG)
    envelope = swept_envelope(points)
    assert envelope.maximum_radius_m > 10
    assert envelope.maximum_trailer_angle_rad < math.pi


def test_reverse_steering_changes_sign():
    state = TractorTrailerState()
    left = advance(state, 5.0, math.radians(20), 1.0, CONFIG)
    right = advance(state, 5.0, math.radians(-20), 1.0, CONFIG)
    assert left.tractor_heading_rad > 0
    assert right.tractor_heading_rad < 0


def test_bad_maneuver_inputs_are_rejected():
    with pytest.raises(ValueError):
        simulate_maneuver(5.0, 0.0, -1.0, 0.1, CONFIG)
    with pytest.raises(ValueError):
        simulate_maneuver(5.0, 0.0, 1.0, 0.0, CONFIG)


def test_initial_state_is_not_mutated():
    initial = TractorTrailerState(x_m=10, y_m=-4)
    _ = simulate_maneuver(5.0, 0.0, 1.0, 0.1, CONFIG, initial)
    assert initial == TractorTrailerState(x_m=10, y_m=-4)
