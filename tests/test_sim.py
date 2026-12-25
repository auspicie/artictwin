from dataclasses import replace
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd
import pytest
from synthetic import GIVE_WAY_R, four_arm_lanes, on_circle

from artictwin.data.geometry import build_roundabout
from artictwin.data.passages import describe_site
from artictwin.sim import simulate as sim
from artictwin.sim.demand import position_along
from artictwin.sim.network import lane_paths, write_network
from artictwin.sim.simulate import Drivers, ring_edges

IDENTICAL = Drivers(speed_spread=0, time_gap_spread=0)


@pytest.fixture(scope="module")
def site():
    return build_roundabout(four_arm_lanes(), [on_circle(GIVE_WAY_R, np.arange(0, 40, 5))])


@pytest.fixture
def run(site, monkeypatch):
    """Simulate a list of (id, entry, exit, depart time, group) on the made-up roundabout."""

    def build(name, near_mps, ring_mps, visibility_m, folder):
        paths = lane_paths(four_arm_lanes(), site)
        return write_network(paths, folder / "net.net.xml", GIVE_WAY_R, near_mps, ring_mps, visibility_m)

    monkeypatch.setattr(sim, "build", build)
    monkeypatch.setattr(sim, "load_roundabout", lambda name: site)

    def go(rows, folder, drivers=IDENTICAL):
        demand = pd.DataFrame(rows, columns=["track_id", "entry_arm", "exit_arm", "depart_s", "group"])
        demand = demand.assign(recording="r1", depart_edge="in", depart_pos_m=60.0)
        articulated = demand["group"] == "lorry_with_trailer"
        demand["cab_only"] = articulated
        demand["length_m"] = np.where(articulated, 3.0, 4.5)
        demand["sim_length_m"] = np.where(articulated, 16.5, 4.5)
        windows = pd.DataFrame({"end_s": [90.0], "offset_s": [0.0]}, index=["r1"])
        tracks, safety = sim.simulate("made-up", demand, windows, drivers, 1, folder)
        vehicles, _ = describe_site(tracks, replace(site, centre=(0.0, 0.0)))
        return vehicles.set_index("track_id"), safety, tracks

    return go


def test_circulating_traffic_has_priority_and_every_route_exists(site, tmp_path):
    path = write_network(lane_paths(four_arm_lanes(), site), tmp_path / "n.net.xml", GIVE_WAY_R)
    root = ET.parse(path).getroot()
    states = {
        c.get("from"): c.get("state") for c in root.iter("connection") if c.get("to").startswith("merge_")
    }
    assert {k: v for k, v in states.items() if k.startswith("near_")} == {f"near_{a}": "m" for a in "ENWS"}
    assert all(v == "M" for k, v in states.items() if k.startswith("diverge_"))
    edges = {e.get("id") for e in root.iter("edge")}
    for entry in "ENWS":
        for exit_ in "ENWS":
            assert set(ring_edges(["E", "N", "W", "S"], entry, exit_)) <= edges


def test_vehicles_take_their_planned_route(run, tmp_path):
    rows = [(f"r1_{a}{b}", a, b, 8.0 * i, "light") for i, (a, b) in enumerate(["EW", "NE", "WW", "SN"])]
    vehicles, safety, _ = run(rows, tmp_path)
    assert (vehicles["status"] == "complete").all()
    for name, v in vehicles.iterrows():
        assert v["entry_arm"] + v["exit_arm"] == name[-2:]
    assert safety["collisions"] == 0


def test_entering_driver_waits_for_circulating_traffic(run, tmp_path):
    alone, _, _ = run([("r1_a", "N", "S", 1.0, "light")], tmp_path)
    stream = [(f"r1_{i}", "E", "S", 1.0 * i, "light") for i in range(8)]
    busy, _, _ = run([*stream, ("r1_a", "N", "S", 3.0, "light")], tmp_path)
    wait = busy.loc["r1_a", "entry_s"] - 3.0 - (alone.loc["r1_a", "entry_s"] - 1.0)
    assert wait > 2


def test_lorry_is_recorded_as_its_cab_but_occupies_its_full_length(run, tmp_path):
    rows = [("r1_lorry", "E", "W", 1.0, "lorry_with_trailer"), ("r1_car", "E", "W", 4.0, "light")]
    vehicles, _, tracks = run(rows, tmp_path)
    assert vehicles.loc["r1_lorry", "length_m"] == 3.0
    both = tracks.pivot(index="frame", columns="track_id", values=["x_m", "y_m"]).dropna()
    distance = np.hypot(
        both["x_m"]["r1_lorry"] - both["x_m"]["r1_car"], both["y_m"]["r1_lorry"] - both["y_m"]["r1_car"]
    )
    straight = distance.iloc[: len(distance) // 4]
    assert straight.min() > 16.5 - 1.5 + 2.25  # cab centre to car centre, with the trailer in between


def test_position_along_a_bent_path():
    path = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])
    assert position_along(path, 4.0, 1.0) == pytest.approx(4.0)
    assert position_along(path, 11.0, 5.0) == pytest.approx(15.0)
