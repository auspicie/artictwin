import pandas as pd
import pytest

from artictwin.data.geometry import Arm, Roundabout
from artictwin.data.traffic import headways, queue_spacing

SITE = Roundabout((0.0, 0.0), 17.0, 20.0, (Arm("E", 2, 15, -15),))


def arrivals(*rows):
    columns = ["track_id", "group", "upstream_front_s", "upstream_rear_s", "entry_s"]
    return pd.DataFrame(rows, columns=columns).assign(recording="r1", entry_arm="E")


def test_headway_and_net_gap_to_the_vehicle_ahead():
    v = headways(arrivals(("a", "light", 0.0, 0.5, 2.0), ("b", "light", 3.0, 3.5, 5.0)))
    assert v[["track_id", "headway_s", "net_gap_s"]].values.tolist() == [["b", 3.0, 2.5]]


def test_net_gap_behind_a_lorry_with_trailer_is_unknown():
    v = headways(arrivals(("a", "lorry_with_trailer", 0.0, 0.3, 2.0), ("b", "light", 3.0, 3.5, 5.0)))
    assert v["headway_s"].tolist() == [3.0]
    assert v["net_gap_s"].isna().all()


def test_vehicle_not_seen_upstream_does_not_distort_its_follower():
    unseen = ("b", "light", None, None, 3.0)
    v = headways(arrivals(("a", "light", 0.0, 0.5, 2.0), unseen, ("c", "light", 4.0, 4.5, 6.0)))
    assert v.empty


def test_queue_spacing_is_rear_bumper_to_front_bumper():
    def stopped(track, x):
        return {"track_id": track, "x_m": x, "group": "light", "length_m": 4.0}

    df = pd.DataFrame([stopped("a", 24.0), stopped("b", 30.5)]).assign(
        recording="r1", frame=0, time_s=0.0, y_m=0.0, heading_rad=3.141592653589793, speed_mps=0.0
    )
    vehicles = pd.DataFrame({"track_id": ["a", "b"], "entry_arm": "E", "entry_s": [5.0, 8.0]})
    spacing = queue_spacing(df, vehicles, SITE)["spacing_m"]
    assert spacing.to_dict() == {"b": pytest.approx(2.5)}
