import numpy as np
import pandas as pd
import pytest

from artictwin.data.load import FPS
from artictwin.data.motion import failures, track_checks


def moving_car(frames=120, speed=10.0):
    n = np.arange(frames)
    return pd.DataFrame(
        {
            "track_id": "car",
            "group": "light",
            "frame": n,
            "x_m": n / FPS * speed,
            "y_m": 0.0,
            "heading_rad": 0.0,
            "speed_mps": speed,
            "accel_tan_mps2": 0.0,
        }
    )


def failed_checks(df):
    row = failures(track_checks(df)).iloc[0]
    return list(row.index[row])


def test_steady_car_passes_every_check():
    assert failed_checks(moving_car()) == []


def test_stationary_car_is_not_a_heading_fault():
    car = moving_car(speed=0.0)
    car["heading_rad"] = 2.0
    assert failed_checks(car) == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda d: d.head(30), ["duration_s"]),
        (lambda d: d.drop(index=60), ["missing_frames"]),
        (lambda d: d.assign(heading_rad=np.pi), ["heading_error_deg"]),
        (lambda d: d.assign(x_m=d["x_m"] + 2 * (d["frame"] >= 60)), ["position_jump_m"]),
    ],
)
def test_each_fault_is_reported(change, expected):
    assert failed_checks(change(moving_car())) == expected
