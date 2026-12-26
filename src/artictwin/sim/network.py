"""Build a SUMO network of a roundabout from the openDD lane map.

The origin is the centre of the roundabout. Every arm has one entry and one exit, named after the
arm: in_E, near_E (the last stretch before the give-way line) and out_E. Slip lanes that never touch
the roundabout are left out.
"""

import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import sumo

from artictwin.data.geometry import (
    Lane,
    Roundabout,
    crossing_angle,
    load_roundabout,
    read_lanes,
    read_map,
    ring_lanes,
    wrap,
)
from artictwin.data.paths import INTERIM

BIN = Path(sumo.SUMO_HOME) / "bin"
NEAR_M = 12.0  # length of the slower stretch before the give-way line
OPEN_ROAD_MPS = 13.89  # 50 km/h
APPROACH_LENGTH_M = 150.0  # measured from the centre; further than any vehicle was first seen


def length(points: np.ndarray) -> float:
    return float(np.hypot(*np.diff(points, axis=0).T).sum())


def join(parts: list[np.ndarray]) -> np.ndarray:
    points = np.vstack(parts)
    keep = np.r_[True, np.hypot(*np.diff(points, axis=0).T) > 0.05]
    return points[keep]


def extend(points: np.ndarray, radius: float) -> np.ndarray:
    """Continue the end of a path in a straight line until it is radius metres from the origin."""
    end = points[-1]
    direction = end - points[-2]
    direction = direction / np.hypot(*direction)
    along = float(end @ direction)
    distance = -along + np.sqrt(along**2 - end @ end + radius**2)
    return np.vstack([points, end + distance * direction])


def lane_paths(lanes: dict[int, Lane], site: Roundabout) -> dict[str, np.ndarray]:
    """Paths of every entry, exit and piece of the ring, relative to the centre."""
    ring = ring_lanes(lanes)
    centre = np.array(site.centre)
    before = {s: i for i, lane in lanes.items() for s in lane.successors if i not in ring}

    def arm_at(path: np.ndarray, angles: dict[str, float]) -> str:
        angle = crossing_angle(path, site.give_way_radius_m)
        return min(angles, key=lambda name: abs(wrap(angle - angles[name])))

    paths, merges, diverges = {}, {}, {}
    for i, lane in lanes.items():
        joins = [s for s in lane.successors if s in ring]
        if i not in ring and joins:
            parts, j = [lane.points], i
            while j in before:
                j = before[j]
                parts.insert(0, lanes[j].points)
            path = join(parts) - centre
            name = arm_at(path, {a.name: a.entry_deg for a in site.arms})
            paths[f"in_{name}"] = extend(path[::-1], APPROACH_LENGTH_M)[::-1]
            merges[joins[0]] = name
        if i in ring:
            for s in set(lane.successors) - ring:
                parts, first = [lanes[s].points], s
                while lanes[s].successors and lanes[s].successors[0] in lanes:
                    s = lanes[s].successors[0]
                    parts.append(lanes[s].points)
                path = join(parts) - centre
                name = arm_at(path, {a.name: a.exit_deg for a in site.arms})
                paths[f"out_{name}"] = extend(path, APPROACH_LENGTH_M)
                diverges[i] = name
                assert first not in ring

    # Walk once round the ring, cutting it wherever an entry joins or an exit leaves.
    start = next(iter(merges))
    node, parts, i = f"merge_{merges[start]}", [], start
    while True:
        parts.append(lanes[i].points)
        following = next(s for s in lanes[i].successors if s in ring)
        end = (
            f"diverge_{diverges[i]}"
            if i in diverges
            else f"merge_{merges[following]}"
            if following in merges
            else None
        )
        if end:
            paths[f"{node}>{end}"] = join(parts) - centre
            node, parts = end, []
            if i in diverges and following in merges:
                raise ValueError("An exit and an entry share one point")
        i = following
        if i == start:
            return paths


def split_at(path: np.ndarray, radius: float) -> tuple[np.ndarray, np.ndarray]:
    """Cut an inward path where it first comes within radius of the origin."""
    r = np.hypot(*path.T)
    i = int(np.argmax(r < radius))
    cut = path[i - 1] + (path[i] - path[i - 1]) * (r[i - 1] - radius) / (r[i - 1] - r[i])
    return np.vstack([path[:i], cut]), np.vstack([cut, path[i:]])


def site_paths(site_name: str) -> dict[str, np.ndarray]:
    site = load_roundabout(site_name)
    return lane_paths(read_lanes(read_map(site_name)), site)


def build(
    site_name: str, near_mps: float, ring_mps: float, visibility_m: float, folder: Path = INTERIM / "sumo"
) -> Path:
    """Write the network for a site and return its path."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{site_name}.net.xml"
    radius = load_roundabout(site_name).give_way_radius_m
    return write_network(site_paths(site_name), target, radius, near_mps, ring_mps, visibility_m)


def write_network(
    paths: dict[str, np.ndarray],
    target: Path,
    give_way_radius_m: float,
    near_mps: float = OPEN_ROAD_MPS,
    ring_mps: float = OPEN_ROAD_MPS,
    visibility_m: float = 4.5,
) -> Path:
    """Write and convert the network. visibility_m is how far from the line drivers can judge a gap."""
    paths = dict(paths)
    for name in [n for n in paths if n.startswith("in_")]:
        paths[name], paths[name.replace("in_", "near_")] = split_at(paths[name], give_way_radius_m + NEAR_M)
    nodes, edges = ET.Element("nodes"), ET.Element("edges")
    places = {}
    for name, path in paths.items():
        if ">" in name:
            start, end = name.split(">")
        else:
            side, arm = name.split("_")
            start, end = {
                "in": (f"far_in_{arm}", f"near_{arm}"),
                "near": (f"near_{arm}", f"merge_{arm}"),
                "out": (f"diverge_{arm}", f"far_out_{arm}"),
            }[side]
        if ">" in name or start not in places:
            places[start] = path[0]
        if ">" in name or end not in places:
            places[end] = path[-1]
        circulating = ">" in name
        speed = ring_mps if circulating else near_mps if name.startswith("near") else OPEN_ROAD_MPS
        ET.SubElement(
            edges,
            "edge",
            id=name.replace(">", "_to_"),
            **{"from": start, "to": end},
            numLanes="1",
            speed=f"{speed:.3f}",
            priority="2" if circulating else "1",
            shape=" ".join(f"{x:.3f},{y:.3f}" for x, y in path),
            spreadType="center",
        )
    for name, (x, y) in places.items():
        kind = "priority" if name.startswith(("merge", "diverge", "near")) else "dead_end"
        ET.SubElement(nodes, "node", id=name, x=f"{x:.3f}", y=f"{y:.3f}", type=kind)
    ring = [n for n in paths if ">" in n]
    ET.SubElement(
        edges,
        "roundabout",
        nodes=" ".join(sorted({p for n in ring for p in n.split(">")})),
        edges=" ".join(n.replace(">", "_to_") for n in ring),
    )
    connections = ET.Element("connections")
    after = {p.split(">")[0]: p.replace(">", "_to_") for p in ring}
    for name in [n for n in paths if n.startswith("near_")]:
        onward = after[name.replace("near_", "merge_")]
        attributes = {"from": name, "to": onward, "fromLane": "0", "toLane": "0"}
        ET.SubElement(connections, "connection", attributes, visibility=f"{visibility_m:.2f}")
    stem = target.name.removesuffix(".net.xml")
    files = {}
    for kind, element in (("nod", nodes), ("edg", edges), ("con", connections)):
        files[kind] = target.with_name(f"{stem}.{kind}.xml")
        ET.indent(element)
        ET.ElementTree(element).write(files[kind], encoding="utf-8")
    command = [
        BIN / "netconvert",
        "--node-files", files["nod"],
        "--edge-files", files["edg"],
        "--connection-files", files["con"],
        "--output-file", target,
        "--offset.disable-normalization",
        "--no-turnarounds",
        "--junctions.limit-turn-speed", "-1",
        "--junctions.corner-detail", "10",
        "--junctions.internal-link-detail", "20",
        "--default.junctions.radius", "1",
    ]  # fmt: skip
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return target
