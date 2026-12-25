"""Steady-turn and turning-envelope measurements for the ideal vehicle."""

import math
from dataclasses import dataclass

from .kinematics import (
    TractorTrailerConfig,
    steady_turn_radius,
)
from .sweep import simulate_maneuver, swept_envelope


@dataclass(frozen=True)
class TurningReport:
    steering_rad: float
    tractor_radius_m: float
    left_radius_m: float
    right_radius_m: float
    maximum_trailer_angle_rad: float
    body_overlap: bool

    def as_dict(self) -> dict[str, float | bool]:
        return {
            "steering_deg": round(math.degrees(self.steering_rad), 3),
            "tractor_radius_m": round(self.tractor_radius_m, 3),
            "left_radius_m": round(self.left_radius_m, 3),
            "right_radius_m": round(self.right_radius_m, 3),
            "maximum_trailer_angle_deg": round(
                math.degrees(self.maximum_trailer_angle_rad),
                3,
            ),
            "body_overlap": self.body_overlap,
        }


def turning_report(
    steering_deg: float = 35.0,
    speed_mps: float = 5.0,
    duration_s: float = 8.0,
    dt_s: float = 0.05,
    config: TractorTrailerConfig | None = None,
) -> TurningReport:
    """Measure left/right turns. This is a model report, not UK certification."""
    if config is None:
        config = TractorTrailerConfig()
    if not math.isfinite(steering_deg) or abs(steering_deg) > math.degrees(
        config.maximum_steering_rad,
    ):
        raise ValueError("steering_deg is outside the vehicle steering limit")

    steering = math.radians(steering_deg)
    left = swept_envelope(
        simulate_maneuver(speed_mps, steering, duration_s, dt_s, config),
    )
    right = swept_envelope(
        simulate_maneuver(speed_mps, -steering, duration_s, dt_s, config),
    )
    tractor_radius = steady_turn_radius(speed_mps, steering, config)

    return TurningReport(
        steering_rad=steering,
        tractor_radius_m=tractor_radius,
        left_radius_m=left.maximum_radius_m,
        right_radius_m=right.maximum_radius_m,
        maximum_trailer_angle_rad=max(
            left.maximum_trailer_angle_rad,
            right.maximum_trailer_angle_rad,
        ),
        body_overlap=left.body_overlap or right.body_overlap,
    )
