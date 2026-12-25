"""Run SUMO and return the simulated vehicles in the same form as the drone data."""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

from artictwin.data.geometry import load_roundabout
from artictwin.sim.network import BIN, build

STEP_S = 0.1
BEHAVIOUR = (
    "--step-length", str(STEP_S),
    "--time-to-teleport", "-1",
    "--time-to-impatience", "0",
    "--collision.action", "warn",
    "--collision.check-junctions",
)  # fmt: skip
HELD_BACK_S = 0.5  # a vehicle this late had no room to appear, because of a queue


@dataclass(frozen=True)
class Drivers:
    """Driver settings. Values here are starting points; calibrated ones are in configs/drivers.yaml."""

    near_mps: float = 7.5  # speed limit just before the give-way line, for a typical car
    ring_mps: float = 7.5  # speed limit on the ring, for a typical car
    speed_spread: float = 0.13  # standard deviation of each driver's preferred speed, as a share
    large_rigid_speed: float = 0.80  # preferred speed relative to a car
    articulated_speed: float = 0.71
    visibility_m: float = 25.0  # distance from the line at which a driver can judge a gap
    time_gap_light_s: float = 1.0  # spare time a driver wants before and after circulating traffic
    time_gap_long_s: float = 1.5
    assertive_light: float = 0.6  # 0 never makes circulating traffic slow down, 1 readily does
    assertive_long: float = 0.6
    driver_spread: float = 0.3  # share by which drivers differ in time gap and assertiveness
    following_s: float = 1.0
    queue_gap_m: float = 2.3
    accel_light: float = 2.0
    accel_long: float = 1.2
    decel: float = 3.0


def write_routes(demand: pd.DataFrame, arms: list[str], drivers: Drivers, seed: int, target: Path) -> None:
    demand = demand.sort_values("depart_s")  # SUMO ignores vehicles that are out of order
    rng = np.random.default_rng(seed)
    root = ET.Element("routes")
    normal = rng.standard_normal((len(demand), 2)).clip(-2.5, 2.5)
    relative_speed = {
        "large_rigid": drivers.large_rigid_speed,
        "lorry_with_trailer": drivers.articulated_speed,
    }
    for v, (n_speed, n_gap) in zip(demand.itertuples(), normal, strict=True):
        long = v.group != "light"
        factor = relative_speed.get(v.group, 1.0) * (1 + drivers.speed_spread * n_speed)
        gap = drivers.time_gap_long_s if long else drivers.time_gap_light_s
        assertive = drivers.assertive_long if long else drivers.assertive_light
        cautious = drivers.driver_spread * n_gap  # cautious drivers want more time and assert less
        ET.SubElement(
            root,
            "vType",
            id=f"type_{v.track_id}",
            vClass="trailer" if v.group == "lorry_with_trailer" else "truck" if long else "passenger",
            length=f"{v.sim_length_m:.2f}",
            minGap=f"{drivers.queue_gap_m:.2f}",
            tau=f"{drivers.following_s:.2f}",
            accel=f"{drivers.accel_long if long else drivers.accel_light:.2f}",
            decel=f"{drivers.decel:.2f}",
            emergencyDecel="8",
            speedFactor=f"{factor:.3f}",
            speedDev="0",
            maxSpeed="40",
            jmTimegapMinor=f"{max(gap * (1 + cautious), 0.05):.3f}",
            impatience=f"{np.clip(assertive * (1 - cautious), 0, 1):.3f}",
        )
        edges = ["in_" + v.entry_arm] if v.depart_edge == "in" else []
        edges += ["near_" + v.entry_arm, *ring_edges(arms, v.entry_arm, v.exit_arm), "out_" + v.exit_arm]
        vehicle = ET.SubElement(
            root,
            "vehicle",
            id=v.track_id,
            type=f"type_{v.track_id}",
            depart=f"{v.depart_s:.2f}",
            departPos=f"{v.depart_pos_m:.2f}",
            departSpeed="max",  # the fastest speed that is safe behind the vehicle ahead
        )
        ET.SubElement(vehicle, "route", edges=" ".join(edges))
    ET.ElementTree(root).write(target, encoding="utf-8")


def ring_edges(arms: list[str], entry: str, exit_: str) -> list[str]:
    """Ring edges from an entry to an exit, with arms listed anticlockwise.

    Returning to the same arm means a full circle.
    """
    edges, i = [], arms.index(entry)
    while True:
        following = arms[(i + 1) % len(arms)]
        edges.append(f"merge_{arms[i]}_to_diverge_{following}")
        if following == exit_:
            return edges
        edges.append(f"diverge_{following}_to_merge_{following}")
        i += 1
        i %= len(arms)


def write_scenario(
    site_name: str, demand: pd.DataFrame, drivers: Drivers, seed: int, folder: Path
) -> tuple[Path, Path]:
    """Write the network and the traffic, and return both paths."""
    folder.mkdir(parents=True, exist_ok=True)
    network = build(site_name, drivers.near_mps, drivers.ring_mps, drivers.visibility_m, folder)
    routes = folder / "routes.xml"
    arms = [arm.name for arm in load_roundabout(site_name).arms]
    write_routes(demand, arms, drivers, seed, routes)
    return network, routes


def simulate(
    site_name: str, demand: pd.DataFrame, windows: pd.DataFrame, drivers: Drivers, seed: int, folder: Path
) -> tuple[pd.DataFrame, dict]:
    """Simulate every recording in turn. Returns drone-style tracks and safety counts from SUMO."""
    network, routes = write_scenario(site_name, demand, drivers, seed, folder)
    output, statistics = folder / "fcd.parquet", folder / "statistics.xml"
    end = float(windows["offset_s"].iloc[-1] + windows["end_s"].iloc[-1])
    command = [
        BIN / "sumo",
        "--net-file", network,
        "--route-files", routes,
        "--end", f"{end:.1f}",
        "--seed", str(seed),
        "--fcd-output", output,
        "--fcd-output.attributes", "id,x,y,angle,speed",
        "--statistic-output", statistics,
        "--no-step-log",
        "--no-warnings",
        *BEHAVIOUR,
    ]  # fmt: skip
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    root = ET.parse(statistics).getroot()
    loaded = int(root.find("vehicles").get("loaded"))
    if loaded != len(demand):
        raise RuntimeError(f"SUMO loaded {loaded} of {len(demand)} vehicles")
    safety = {
        "collisions": int(root.find("safety").get("collisions")),
        "emergency_braking": int(root.find("safety").get("emergencyBraking")),
        "not_inserted": int(root.find("vehicles").get("waiting")),
    }
    tracks = as_drone_data(pd.read_parquet(output), demand, windows)
    planned = demand.set_index("track_id")
    planned_s = planned["depart_s"] - planned["recording"].map(windows["offset_s"])
    late = tracks.groupby("track_id")["time_s"].min() - planned_s
    safety["held_back_by_queue"] = int((late > HELD_BACK_S).sum())
    return tracks, safety


def as_drone_data(raw: pd.DataFrame, demand: pd.DataFrame, windows: pd.DataFrame) -> pd.DataFrame:
    """Convert SUMO output to the columns used for openDD.

    SUMO reports the front of a vehicle; openDD reports the centre of its box. For a lorry with a
    trailer that box often covers only the cab, so the recorded length is used here, not the simulated one.
    """
    raw = raw.rename(columns=lambda c: c.removeprefix("vehicle_").removeprefix("timestep_"))
    fixed = demand.set_index("track_id")[["recording", "group", "cab_only", "length_m"]]
    df = raw.join(fixed, on="id").rename(columns={"id": "track_id", "speed": "speed_mps"})
    df["time_s"] = df["time"] - df["recording"].map(windows["offset_s"])
    df = df[df["time_s"] <= df["recording"].map(windows["end_s"])]
    df["frame"] = (df["time_s"] / STEP_S).round().astype(int)
    df["heading_rad"] = np.radians(90 - df["angle"])
    df["x_m"] = df["x"] - np.cos(df["heading_rad"]) * df["length_m"] / 2
    df["y_m"] = df["y"] - np.sin(df["heading_rad"]) * df["length_m"] / 2
    return df.drop(columns=["time", "x", "y", "angle"])
