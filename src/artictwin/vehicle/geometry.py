"""Points and rectangles for the tractor and trailer."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Point2D:
    x_m: float
    y_m: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.x_m) or not math.isfinite(self.y_m):
            raise ValueError("Point2D coordinates must be finite")


@dataclass(frozen=True)
class RectangleSpec:
    length_m: float
    width_m: float

    def __post_init__(self) -> None:
        if self.length_m <= 0 or self.width_m <= 0:
            raise ValueError("rectangle dimensions must be greater than zero")
        if not math.isfinite(self.length_m) or not math.isfinite(self.width_m):
            raise ValueError("rectangle dimensions must be finite")


@dataclass(frozen=True)
class Box2D:
    corners_m: tuple[Point2D, Point2D, Point2D, Point2D]

    @property
    def centre_m(self) -> Point2D:
        return Point2D(
            sum(p.x_m for p in self.corners_m) / 4,
            sum(p.y_m for p in self.corners_m) / 4,
        )


def rotate_point(point: Point2D, heading_rad: float) -> Point2D:
    cos, sin = math.cos(heading_rad), math.sin(heading_rad)
    return Point2D(cos * point.x_m - sin * point.y_m, sin * point.x_m + cos * point.y_m)


def rectangle_around(
    centre_m: Point2D,
    heading_rad: float,
    spec: RectangleSpec,
    length_from_centre_m: float = 0.5,
) -> Box2D:
    """Create a vehicle box with ``length_from_centre_m`` at the forward fraction.

    The fraction is used to place the centre before/behind the middle. The default
    0.5 places equal lengths fore and aft.
    """
    if not 0 <= length_from_centre_m <= 1:
        raise ValueError("length_from_centre_m must be from 0 to 1")
    forward = spec.length_m * length_from_centre_m
    aft = spec.length_m - forward
    half_width = spec.width_m / 2
    local = (
        Point2D(forward, -half_width),
        Point2D(forward, half_width),
        Point2D(-aft, half_width),
        Point2D(-aft, -half_width),
    )
    corners = tuple(
        Point2D(
            centre_m.x_m + rotate_point(p, heading_rad).x_m,
            centre_m.y_m + rotate_point(p, heading_rad).y_m,
        )
        for p in local
    )
    return Box2D(corners)  # type: ignore[arg-type]


def boxes_overlap(a: Box2D, b: Box2D) -> bool:
    """Use separating-axis test for two convex vehicle boxes."""
    for box in (a, b):
        for i in range(4):
            p1, p2 = box.corners_m[i], box.corners_m[(i + 1) % 4]
            axis = (-(p2.y_m - p1.y_m), p2.x_m - p1.x_m)
            length = math.hypot(*axis)
            axis = (axis[0] / length, axis[1] / length)
            va = [p.x_m * axis[0] + p.y_m * axis[1] for p in a.corners_m]
            vb = [p.x_m * axis[0] + p.y_m * axis[1] for p in b.corners_m]
            if max(va) < min(vb) or max(vb) < min(va):
                return False
    return True
