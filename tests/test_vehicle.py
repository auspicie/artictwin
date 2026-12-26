import math

import numpy as np
import pytest

from artictwin.vehicle import (
    Point2D,
    RectangleSpec,
    TractorTrailerConfig,
    TractorTrailerState,
    advance,
    hitch_point,
    trailer_rear_axle,
)
from artictwin.vehicle.geometry import boxes_overlap, rectangle_around

CONFIG = TractorTrailerConfig(
    tractor_wheelbase_m=3.8,
    hitch_ahead_of_rear_axle_m=0.0,
    trailer_length_m=13.6,
)


def test_straight_motion_keeps_trailer_aligned():
    state = TractorTrailerState()
    next_state = state
    for _ in range(100):
        next_state = advance(next_state, speed_mps=8.0, steering_rad=0.0, dt_s=0.01, config=CONFIG)

    assert next_state.x_m == pytest.approx(8.0, abs=1e-6)
    assert next_state.y_m == pytest.approx(0.0, abs=1e-6)
    assert next_state.tractor_heading_rad == pytest.approx(0.0, abs=1e-9)
    assert next_state.trailer_heading_rad == pytest.approx(0.0, abs=1e-9)


def test_reverse_motion_moves_the_position_backwards():
    state = TractorTrailerState()
    next_state = advance(state, speed_mps=-5.0, steering_rad=0.0, dt_s=1.0, config=CONFIG)
    assert next_state.x_m == pytest.approx(-5.0, abs=1e-6)
    assert next_state.y_m == pytest.approx(0.0, abs=1e-6)


def test_full_lock_rejects_an_impossible_steering_command():
    with pytest.raises(ValueError, match="steering_rad"):
        advance(
            TractorTrailerState(),
            speed_mps=5.0,
            steering_rad=CONFIG.maximum_steering_rad + 0.01,
            dt_s=0.1,
            config=CONFIG,
        )


@pytest.mark.parametrize(
    ("name", "bad"),
    [
        ("tractor_wheelbase_m", -1),
        ("hitch_ahead_of_rear_axle_m", -1),
        ("trailer_length_m", -1),
    ],
)
def test_bad_dimensions_are_rejected(name, bad):
    with pytest.raises(ValueError):
        TractorTrailerConfig(**{name: bad})


def test_zero_wheelbase_and_zero_trailer_are_rejected():
    with pytest.raises(ValueError):
        TractorTrailerConfig(tractor_wheelbase_m=0)
    with pytest.raises(ValueError):
        TractorTrailerConfig(trailer_length_m=0)


def test_exact_straight_circle_solution_for_left_turn():
    steering = math.radians(20)
    speed = 5.0
    dt = 0.01
    state = TractorTrailerState()
    radius = CONFIG.tractor_wheelbase_m / math.tan(steering)

    for _ in range(500):
        state = advance(state, speed, steering, dt, CONFIG)

    elapsed = dt * 500
    expected_heading = speed / CONFIG.tractor_wheelbase_m * math.tan(steering) * elapsed
    expected_x = radius * math.sin(expected_heading)
    expected_y = radius * (1 - math.cos(expected_heading))

    assert state.tractor_heading_rad == pytest.approx(expected_heading, abs=0.02)
    assert state.x_m == pytest.approx(expected_x, abs=0.15)
    assert state.y_m == pytest.approx(expected_y, abs=0.15)


def test_a_straight_line_turns_the_trailer_towards_the_track():
    state = TractorTrailerState()
    for _ in range(100):
        state = advance(state, 5.0, math.radians(20), 0.01, CONFIG)

    assert state.tractor_heading_rad > state.trailer_heading_rad
    assert abs(state.tractor_heading_rad - state.trailer_heading_rad) < 0.7


def test_hitch_and_trailer_rear_are_on_the_vehicle_heading():
    state = TractorTrailerState(x_m=10, y_m=20, tractor_heading_rad=0.0, trailer_heading_rad=0.0)
    hitch = hitch_point(state, CONFIG)
    rear = trailer_rear_axle(state, CONFIG)
    assert hitch == Point2D(10, 20)
    assert rear == Point2D(10 - CONFIG.trailer_length_m, 20)


def test_trailer_rear_follows_the_turning_hitch():
    state = TractorTrailerState()
    state = advance(state, 5.0, math.radians(20), 2.0, CONFIG)
    rear = trailer_rear_axle(state, CONFIG)
    distance_from_hitch = np.hypot(
        rear.x_m - hitch_point(state, CONFIG).x_m,
        rear.y_m - hitch_point(state, CONFIG).y_m,
    )
    assert distance_from_hitch == pytest.approx(CONFIG.trailer_length_m, abs=1e-6)


def test_vehicle_boxes_have_four_corners_and_a_centre():
    tractor = rectangle_around(
        Point2D(0, 0),
        0.0,
        RectangleSpec(length_m=3.8, width_m=2.5),
    )
    assert len(tractor.corners_m) == 4
    assert tractor.centre_m == Point2D(0, 0)


def test_separated_boxes_do_not_overlap():
    tractor = rectangle_around(Point2D(0, 0), 0, RectangleSpec(3.8, 2.5))
    trailer = rectangle_around(Point2D(-20, 0), 0, RectangleSpec(13.6, 2.55))
    assert not boxes_overlap(tractor, trailer)


def test_overlapping_boxes_do_overlap():
    tractor = rectangle_around(Point2D(0, 0), 0, RectangleSpec(3.8, 2.5))
    trailer = rectangle_around(Point2D(-2, 0), 0, RectangleSpec(13.6, 2.55))
    assert boxes_overlap(tractor, trailer)


def test_invalid_box_dimensions_are_rejected():
    with pytest.raises(ValueError):
        RectangleSpec(length_m=0, width_m=2.5)
    with pytest.raises(ValueError):
        RectangleSpec(length_m=10, width_m=-1)
