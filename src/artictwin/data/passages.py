"""Work out where and when each vehicle entered, circulated and left.

Entry is timed when the front of the vehicle crosses the give-way circle, exit when its centre does.
Both work for lorries whose box covers only the cab.
"""

from dataclasses import asdict

import numpy as np
import pandas as pd

from artictwin.data import report
from artictwin.data.geometry import Roundabout, load_roundabout, wrap
from artictwin.data.load import sites
from artictwin.data.paths import INTERIM

ARM_TOLERANCE_DEG = 25.0
OWN_ARM_DEG = 45.0  # an entering vehicle passing its own conflict point is not circulating traffic yet
UPSTREAM_M = 10.0  # further out, many lorries are not in view yet
AT_LINE_M = 5.0  # a vehicle has arrived once its front is this close to the give-way line
BYPASS_MIN_TURN_DEG = 30.0
BYPASS_CLEARANCE_M = 10.0


def nearest_arm(angle: float, arms: dict[str, float]) -> str | None:
    name = min(arms, key=lambda a: abs(wrap(angle - arms[a])))
    return name if abs(wrap(angle - arms[name])) <= ARM_TOLERANCE_DEG else None


def crossing_time(t: np.ndarray, value: np.ndarray, i: int, level: float) -> float:
    """Time between samples i-1 and i at which value reaches level."""
    share = (level - value[i - 1]) / (value[i] - value[i - 1])
    return float(t[i - 1] + share * (t[i] - t[i - 1]))


def describe_track(t, x, y, heading, speed, length, site: Roundabout) -> tuple[dict, list[dict]]:
    """Summarise one track, and list each time it passed in front of an entry."""
    radius = site.give_way_radius_m
    dx, dy = x - site.centre[0], y - site.centre[1]
    fx, fy = dx + np.cos(heading) * length / 2, dy + np.sin(heading) * length / 2
    r, front_r = np.hypot(dx, dy), np.hypot(fx, fy)
    rear_r = np.hypot(2 * dx - fx, 2 * dy - fy)
    angle = np.degrees(np.unwrap(np.arctan2(fy, fx)))
    row = {"start_s": float(t[0]), "end_s": float(t[-1])}

    inside = front_r < radius
    if not inside.any():
        far = min(r[0], r[-1]) > radius + BYPASS_CLEARANCE_M
        turned = abs(wrap(angle[-1] - angle[0])) > BYPASS_MIN_TURN_DEG
        return row | {"status": "bypass" if far and turned else "incomplete"}, []

    first = int(np.argmax(inside))
    if first > 0:
        row["entry_s"] = crossing_time(t, front_r, first, radius)
        row["entry_arm"] = nearest_arm(angle[first], {a.name: a.entry_deg for a in site.arms})
        row["entry_speed_mps"] = float(speed[first])
        upstream = radius + UPSTREAM_M
        for part, distance in (("front", front_r), ("rear", rear_r)):
            i = int(np.argmax(distance < upstream))
            if i > 0:
                row[f"upstream_{part}_s"] = crossing_time(t, distance, i, upstream)
                if part == "front":
                    row["upstream_speed_mps"] = float(speed[i])
        arrived = int(np.argmax(front_r < radius + AT_LINE_M))
        row["arrive_s"] = float(t[arrived])
        row["min_speed_at_line_mps"] = float(speed[arrived : first + 1].min())
    centre_inside = np.flatnonzero(r < radius)
    if len(centre_inside):
        row["ring_speed_mps"] = float(np.median(speed[centre_inside]))
    left = len(centre_inside) > 0 and r[-1] >= radius
    if left:
        last = int(centre_inside[-1]) + 1
        row["exit_s"] = crossing_time(t, r, last, radius)
        exit_angle = np.degrees(np.arctan2(dy[last], dx[last]))
        row["exit_arm"] = nearest_arm(exit_angle, {a.name: a.exit_deg for a in site.arms})
    row["status"] = {
        (True, True): "complete",
        (False, True): "began_inside",
        (True, False): "ended_inside",
        (False, False): "always_inside",
    }[(first > 0, left)]

    passes = []
    for arm in site.arms:
        turns = np.floor((angle - arm.merge_deg) / 360)
        for i in np.flatnonzero((np.diff(turns) == 1) & inside[1:] & inside[:-1]) + 1:
            level = arm.merge_deg + 360 * turns[i]
            if first > 0 and angle[i] - angle[first] < OWN_ARM_DEG:
                if arm.name == row["entry_arm"]:
                    row["merge_s"] = crossing_time(t, angle, i, level)
                continue
            passes.append(
                {
                    "arm": arm.name,
                    "pass_s": crossing_time(t, angle, i, level),
                    "pass_speed_mps": float(speed[i]),
                }
            )
    return row, passes


def describe_site(df: pd.DataFrame, site: Roundabout) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per vehicle, and one row per pass in front of an entry."""
    df = df[df["group"] != "other"].sort_values(["track_id", "frame"])
    starts = np.flatnonzero(df["track_id"].ne(df["track_id"].shift()).to_numpy())
    columns = [df[c].to_numpy(dtype=float) for c in ("time_s", "x_m", "y_m", "heading_rad", "speed_mps")]
    info = (
        df[["recording", "track_id", "group", "cab_only", "length_m"]].iloc[starts].astype({"track_id": str})
    )
    vehicles, passes = [], []
    for start, end, fixed in zip(starts, [*starts[1:], len(df)], info.to_dict("records"), strict=True):
        row, passed = describe_track(*(c[start:end] for c in columns), fixed["length_m"], site)
        vehicles.append(fixed | row)
        passes.extend(fixed | p for p in passed)
    return pd.DataFrame(vehicles), pd.DataFrame(passes)


def run() -> None:
    results = {}
    for name in sites():
        site = load_roundabout(name)
        vehicles, passes = describe_site(pd.read_parquet(INTERIM / f"{name}_checked.parquet"), site)
        vehicles.to_parquet(INTERIM / f"{name}_vehicles.parquet", index=False)
        passes.to_parquet(INTERIM / f"{name}_passes.parquet", index=False)
        complete = vehicles[vehicles["status"] == "complete"]
        valid = complete["entry_arm"].notna() & complete["exit_arm"].notna()
        results[name] = {
            "geometry": asdict(site),
            "vehicles": len(vehicles),
            "status": {k: int(v) for k, v in vehicles["status"].value_counts().items()},
            "complete_with_entry_and_exit_percent": round(100 * float(valid.mean()), 2),
            "passes_in_front_of_entries": len(passes),
        }
        print(name, {k: v for k, v in results[name].items() if k != "geometry"})
    report.save("passages", results)
