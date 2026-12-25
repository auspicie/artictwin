"""Planar kinematic tractor-semitrailer model.

This module is intentionally low-speed and idealised. It does not model tyre slip,
load transfer, suspension, rollover or tyre-road friction.
"""

from .geometry import Box2D, Point2D, RectangleSpec
from .kinematics import (
    TractorTrailerConfig,
    TractorTrailerState,
    advance,
    hitch_point,
    steady_turn_radius,
    trailer_rear_axle,
)
from .sweep import SweepPoint, SweptEnvelope, simulate_maneuver, swept_envelope

__all__ = [
    "Box2D",
    "Point2D",
    "RectangleSpec",
    "TractorTrailerConfig",
    "TractorTrailerState",
    "advance",
    "hitch_point",
    "steady_turn_radius",
    "trailer_rear_axle",
    "SweepPoint",
    "SweptEnvelope",
    "simulate_maneuver",
    "swept_envelope",
]
