"""Swept-body calculations for a tractor-semitrailer model."""

import math
from dataclasses import dataclass

from .geometry import Box2D, Point2D, RectangleSpec, boxes_overlap, rectangle_around
from .kinematics import (
    TractorTrailerConfig,
    TractorTrailerState,
    advance,
    hitch_point,
    trailer_rear_axle,
)


@dataclass(frozen=True)
class SweepPoint:
    state: TractorTrailerState
    hitch: Point2D
    trailer_rear: Point2D
    tractor_box: Box2D
    trailer_box: Box2D


@dataclass(frozen=True)
class SweptEnvelope:
    maximum_radius_m: float
    maximum_trailer_angle_rad: float
    body_overlap: bool


TRACTOR_LENGTH_M = 6.5
TRACTOR_WIDTH_M = 2.5


def tractor_box(state: TractorTrailerState) -> Box2D:
    """Place a 6.5 m by 2.5 m box around the rear-axle state."""
    centre = Point2D(
        state.x_m + 2.7 * math.cos(state.tractor_heading_rad),
        state.y_m + 2.7 * math.sin(state.tractor_heading_rad),
    )
    return rectangle_around(
        centre,
        state.tractor_heading_rad,
        RectangleSpec(TRACTOR_LENGTH_M, TRACTOR_WIDTH_M),
    )


def semitrailer_box(state: TractorTrailerState, config: TractorTrailerConfig) -> Box2D:
    """Place a semitrailer box around its hitch and rear axle."""
    hitch = hitch_point(state, config)
    rear = trailer_rear_axle(state, config)
    centre = Point2D((hitch.x_m + rear.x_m) / 2, (hitch.y_m + rear.y_m) / 2)
    return rectangle_around(
        centre,
        state.trailer_heading_rad,
        RectangleSpec(config.trailer_length_m, 2.55),
    )


def simulate_maneuver(
    speed_mps: float,
    steering_rad: float,
    duration_s: float,
    dt_s: float,
    config: TractorTrailerConfig | None = None,
    initial: TractorTrailerState | None = None,
) -> list[SweepPoint]:
    """Simulate a constant-speed, constant-steering maneuver."""
    if config is None:
        config = TractorTrailerConfig()
    if initial is None:
        initial = TractorTrailerState()
    if duration_s < 0 or dt_s <= 0:
        raise ValueError("duration_s must not be negative and dt_s must be greater than zero")

    state = initial
    points = []
    elapsed = 0.0
    while elapsed <= duration_s:
        hitch = hitch_point(state, config)
        rear = trailer_rear_axle(state, config)
        tractor = tractor_box(state)
        trailer = semitrailer_box(state, config)
        points.append(SweepPoint(state, hitch, rear, tractor, trailer))
        if elapsed == duration_s:
            break
        step = min(dt_s, duration_s - elapsed)
        state = advance(state, speed_mps, steering_rad, step, config)
        elapsed += step
    return points


def swept_envelope(points: list[SweepPoint]) -> SweptEnvelope:
    """Summarise maximum radius and trailer angle for a list of swept positions."""
    if not points:
        return SweptEnvelope(0.0, 0.0, False)

    radii = []
    angles = []
    overlap = False
    for point in points:
        angles.append(abs(point.state.trailer_heading_rad - point.state.tractor_heading_rad))
        overlap = overlap or boxes_overlap(point.tractor_box, point.trailer_box)
        for box in (point.tractor_box, point.trailer_box):
            radii.extend(
                math.hypot(p.x_m - points[0].state.x_m, p.y_m - points[0].state.y_m) for p in box.corners_m
            )

    return SweptEnvelope(
        maximum_radius_m=max(radii),
        maximum_trailer_angle_rad=max(angles),
        body_overlap=overlap,
    )
