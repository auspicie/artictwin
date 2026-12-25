"""Low-speed kinematic equations for a tractor and one semitrailer."""

import math
from dataclasses import dataclass

from .geometry import Point2D


@dataclass(frozen=True)
class TractorTrailerConfig:
    """Dimensions and limits of the idealised vehicle."""

    tractor_wheelbase_m: float = 3.8
    hitch_ahead_of_rear_axle_m: float = 0.0
    trailer_length_m: float = 13.6
    maximum_steering_rad: float = math.radians(35)

    def __post_init__(self) -> None:
        for name in ("tractor_wheelbase_m", "hitch_ahead_of_rear_axle_m", "trailer_length_m"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must not be negative")
        if self.tractor_wheelbase_m == 0:
            raise ValueError("tractor_wheelbase_m must be greater than zero")
        if self.trailer_length_m == 0:
            raise ValueError("trailer_length_m must be greater than zero")
        if not 0 < self.maximum_steering_rad < math.pi / 2:
            raise ValueError("maximum_steering_rad must be between zero and pi/2")


@dataclass(frozen=True)
class TractorTrailerState:
    """State at the tractor rear axle.

    ``tractor_heading_rad`` and ``trailer_heading_rad`` are absolute headings.
    """

    x_m: float = 0.0
    y_m: float = 0.0
    tractor_heading_rad: float = 0.0
    trailer_heading_rad: float = 0.0

    def __post_init__(self) -> None:
        values = (self.x_m, self.y_m, self.tractor_heading_rad, self.trailer_heading_rad)
        if not all(math.isfinite(v) for v in values):
            raise ValueError("vehicle state must contain only finite values")


def hitch_point(state: TractorTrailerState, config: TractorTrailerConfig) -> Point2D:
    """Return the tractor hitch point."""
    d = config.hitch_ahead_of_rear_axle_m
    theta = state.tractor_heading_rad
    return Point2D(
        state.x_m + d * math.cos(theta),
        state.y_m + d * math.sin(theta),
    )


def trailer_rear_axle(state: TractorTrailerState, config: TractorTrailerConfig) -> Point2D:
    """Return the centre of the trailer rear axle."""
    hitch = hitch_point(state, config)
    return Point2D(
        hitch.x_m - config.trailer_length_m * math.cos(state.trailer_heading_rad),
        hitch.y_m - config.trailer_length_m * math.sin(state.trailer_heading_rad),
    )


def _derivative(
    state: TractorTrailerState,
    speed_mps: float,
    steering_rad: float,
    config: TractorTrailerConfig,
) -> tuple[float, float, float, float]:
    theta = state.tractor_heading_rad
    psi = state.trailer_heading_rad
    relative = psi - theta
    tractor_turn = speed_mps / config.tractor_wheelbase_m * math.tan(steering_rad)
    trailer_turn = speed_mps / config.trailer_length_m * math.sin(relative)
    return (
        speed_mps * math.cos(theta),
        speed_mps * math.sin(theta),
        tractor_turn,
        -trailer_turn,
    )


def advance(
    state: TractorTrailerState,
    speed_mps: float,
    steering_rad: float,
    dt_s: float,
    config: TractorTrailerConfig | None = None,
) -> TractorTrailerState:
    """Advance one low-speed kinematic step with fourth-order Runge-Kutta."""
    if config is None:
        config = TractorTrailerConfig()
    if not math.isfinite(speed_mps) or not math.isfinite(steering_rad) or not math.isfinite(dt_s):
        raise ValueError("speed_mps, steering_rad and dt_s must be finite")
    if dt_s < 0:
        raise ValueError("dt_s must not be negative")
    if abs(steering_rad) > config.maximum_steering_rad:
        raise ValueError("steering_rad exceeds the vehicle steering limit")

    k1 = _derivative(state, speed_mps, steering_rad, config)
    k2 = _derivative(
        TractorTrailerState(
            state.x_m + dt_s * k1[0] / 2,
            state.y_m + dt_s * k1[1] / 2,
            state.tractor_heading_rad + dt_s * k1[2] / 2,
            state.trailer_heading_rad + dt_s * k1[3] / 2,
        ),
        speed_mps,
        steering_rad,
        config,
    )
    k3 = _derivative(
        TractorTrailerState(
            state.x_m + dt_s * k2[0] / 2,
            state.y_m + dt_s * k2[1] / 2,
            state.tractor_heading_rad + dt_s * k2[2] / 2,
            state.trailer_heading_rad + dt_s * k2[3] / 2,
        ),
        speed_mps,
        steering_rad,
        config,
    )
    k4 = _derivative(
        TractorTrailerState(
            state.x_m + dt_s * k3[0],
            state.y_m + dt_s * k3[1],
            state.tractor_heading_rad + dt_s * k3[2],
            state.trailer_heading_rad + dt_s * k3[3],
        ),
        speed_mps,
        steering_rad,
        config,
    )

    dt = dt_s
    return TractorTrailerState(
        state.x_m + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]),
        state.y_m + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]),
        state.tractor_heading_rad + dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]),
        state.trailer_heading_rad + dt / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3]),
    )


def steady_turn_radius(
    speed_mps: float,
    steering_rad: float,
    config: TractorTrailerConfig | None = None,
) -> float:
    """Exact ideal radius of the tractor rear axle in a constant-speed, constant-steer turn."""
    del speed_mps  # A steady turn on a bicycle model has no speed-dependent radius.
    if config is None:
        config = TractorTrailerConfig()
    if not math.isfinite(steering_rad) or abs(steering_rad) > config.maximum_steering_rad:
        raise ValueError("steering_rad is outside the vehicle steering limit")
    if steering_rad == 0:
        return math.inf
    return abs(config.tractor_wheelbase_m / math.tan(steering_rad))
