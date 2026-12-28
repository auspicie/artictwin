import pandas as pd
import pytest

from artictwin.twin.dashboard import snapshot


def test_dashboard_snapshot():
    frame = pd.DataFrame(
        {
            "time_s": [1.0, 1.0, 1.5],
            "x_m": [0.0, 10.0, 20.0],
            "speed_mps": [5.0, 7.0, 9.0],
        }
    )
    result = snapshot(frame, 1.2)
    assert result.vehicle_count == 2
    assert result.mean_speed_mps == pytest.approx(6.0)
    assert result.mean_gap_m == pytest.approx(10.0)
    assert result.timestamp_error_ms == pytest.approx(200)


def test_dashboard_rejects_negative_timestamp():
    with pytest.raises(ValueError, match="negative"):
        snapshot(pd.DataFrame(), -1)
