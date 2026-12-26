"""Roundabout geometry taken from the openDD lane map."""

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from artictwin.data.paths import RAW


@dataclass(frozen=True)
class Lane:
    points: np.ndarray  # shape (n, 2), UTM metres, in the direction of travel
    successors: tuple[int, ...]


def parse_points(text: str) -> np.ndarray:
    return np.array(re.findall(r"(-?[\d.]+) (-?[\d.]+)", text), dtype=float)


def read_map(site: str) -> pd.DataFrame:
    path = RAW / site / site / f"map_{site}" / f"map_{site}.sqlite"
    with closing(sqlite3.connect(path)) as con:
        return pd.read_sql(f'SELECT * FROM "{site}"', con)


def read_lanes(table: pd.DataFrame) -> dict[int, Lane]:
    rows = table[table["type"] == "trafficLane"]
    lanes = {}
    for identifier, geometry, successors in zip(
        rows["id"], rows["geometry"], rows["successors"], strict=True
    ):
        after = re.findall(r"\d+(?:\.\d+)?", successors) if isinstance(successors, str) else []
        lanes[int(identifier)] = Lane(parse_points(geometry), tuple(int(float(s)) for s in after))
    return lanes


GIVE_WAY_MAX_RADIUS_M = 25.0  # dashed lines further out belong to the approach roads
COMPASS = ("E", "NE", "N", "NW", "W", "SW", "S", "SE")


@dataclass(frozen=True)
class Arm:
    name: str
    entry_deg: float  # where the entry lane crosses the give-way circle
    merge_deg: float  # where the entry lane joins the circulating lane: the conflict point
    exit_deg: float  # where the exit lane crosses the give-way circle


@dataclass(frozen=True)
class Roundabout:
    """Angles are anticlockwise from east about the centre, the direction traffic circulates."""

    centre: tuple[float, float]
    lane_radius_m: float
    give_way_radius_m: float
    arms: tuple[Arm, ...]

    def at_origin(self) -> "Roundabout":
        """The same roundabout centred on (0, 0), which is how the simulation places it."""
        return replace(self, centre=(0.0, 0.0))


def wrap(degrees):
    """Map angles to [-180, 180)."""
    return (np.asarray(degrees) + 180) % 360 - 180


def fit_circle(points: np.ndarray) -> tuple[np.ndarray, float]:
    origin = points.mean(axis=0)
    p = points - origin
    a, b, c = np.linalg.lstsq(np.c_[2 * p, np.ones(len(p))], (p**2).sum(axis=1), rcond=None)[0]
    return origin + (a, b), float(np.sqrt(c + a**2 + b**2))


def ring_lanes(lanes: dict[int, Lane]) -> set[int]:
    """Lanes that lead back to themselves, which are the circulating lanes."""

    def reachable(start: int) -> set[int]:
        seen, todo = set(), list(lanes[start].successors)
        while todo:
            lane = todo.pop()
            if lane in lanes and lane not in seen:
                seen.add(lane)
                todo.extend(lanes[lane].successors)
        return seen

    return {lane for lane in lanes if lane in reachable(lane)}


def crossing_angle(path: np.ndarray, radius: float) -> float:
    """Angle at which a path relative to the centre first crosses a circle."""
    r = np.hypot(*path.T)
    i = int(np.flatnonzero(np.diff(np.sign(r - radius)))[0])
    x, y = path[i] + (path[i + 1] - path[i]) * (radius - r[i]) / (r[i + 1] - r[i])
    return float(np.degrees(np.arctan2(y, x)))


def build_roundabout(lanes: dict[int, Lane], dashed_lines: list[np.ndarray]) -> Roundabout:
    ring = ring_lanes(lanes)
    centre, lane_radius = fit_circle(np.vstack([lanes[i].points for i in sorted(ring)]))
    radii = np.concatenate([np.hypot(*(line - centre).T) for line in dashed_lines])
    give_way = float(np.median(radii[radii < GIVE_WAY_MAX_RADIUS_M]))
    before = {s: i for i, lane in lanes.items() for s in lane.successors if i not in ring}

    entries, exits = [], []
    for i, lane in lanes.items():
        joins = [s for s in lane.successors if s in ring]
        if i not in ring and joins:
            path, j = lane.points, i
            while j in before:
                j = before[j]
                path = np.vstack([lanes[j].points, path])
            merge = np.degrees(np.arctan2(*(lanes[joins[0]].points[0] - centre)[::-1]))
            entries.append((crossing_angle(path - centre, give_way), float(merge), path[0] - centre))
        if i in ring:
            for s in set(lane.successors) - ring:
                path = lanes[s].points
                while lanes[s].successors and lanes[s].successors[0] in lanes:
                    s = lanes[s].successors[0]
                    path = np.vstack([path, lanes[s].points])
                exits.append(crossing_angle(path - centre, give_way))

    arms = []
    for entry, merge, far in entries:
        # Traffic circulates anticlockwise, so each arm's exit comes just before its entry.
        leave = min(exits, key=lambda e: (entry - e) % 360)
        direction = np.degrees(np.arctan2(far[1], far[0]))
        arms.append(Arm(COMPASS[round(direction / 45) % 8], entry, merge, leave))
    arms.sort(key=lambda arm: arm.entry_deg % 360)
    if len({arm.name for arm in arms}) != len(arms):
        raise ValueError("Two arms have the same compass name")
    return Roundabout((float(centre[0]), float(centre[1])), lane_radius, give_way, tuple(arms))


def load_roundabout(site: str) -> Roundabout:
    table = read_map(site)
    dashed = table.loc[(table["markingType"] == "SHORT_DASHED_LINE") & table["geometry"].notna(), "geometry"]
    return build_roundabout(read_lanes(table), [parse_points(g) for g in dashed])
