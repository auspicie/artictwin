import time

import pandas as pd
import pytest

from artictwin.twin.replay import (
    ReplayConfig,
    ReplayController,
    frame_at,
    replay_metrics,
)


def test_replay_config_rejects_bad_values():
    with pytest.raises(ValueError, match="positive"):
        ReplayConfig("rdb7", "rdb7_445", 0.0, 1, 100, 120)
    with pytest.raises(ValueError, match="frame_skip"):
        ReplayConfig("rdb7", "rdb7_445", 1.0, 0, 100, 120)


def test_replay_controller_starts_and_resets():
    controller = ReplayController(10.0, 20.0, 1.0)
    assert controller.timestamp() == 10.0
    controller.play()
    controller.pause()
    assert 10.0 <= controller.timestamp() <= 20.0
    controller.reset()
    assert controller.timestamp() == 10.0
    assert not controller.playing


def test_replay_controller_reaches_the_end():
    controller = ReplayController(10.0, 10.5, 10.0)
    controller.play()
    time.sleep(0.06)
    assert controller.timestamp() == 10.5


def test_playback_speed_must_be_positive():
    controller = ReplayController(10.0, 20.0)
    with pytest.raises(ValueError, match="positive"):
        controller.set_playback_speed(0.0)


def test_frame_at_chooses_the_nearest_timestamp():
    frame = pd.DataFrame(
        {
            "time_s": [0.0, 0.5, 1.0, 1.5],
            "track_id": ["a", "a", "a", "a"],
            "speed_mps": [2.0, 3.0, 4.0, 5.0],
        }
    )
    result = frame_at(frame, 0.4)
    assert result["time_s"].tolist() == [0.5]
    assert result["speed_mps"].tolist() == [3.0]


def test_replay_metrics_report_vehicle_count_and_error():
    frame = pd.DataFrame(
        {
            "time_s": [1.0, 1.0],
            "track_id": ["a", "b"],
            "speed_mps": [5.0, 7.0],
        }
    )
    result = replay_metrics(frame, 1.2)
    assert result["vehicle_count"] == 2
    assert result["mean_speed_mps"] == 6.0
    assert result["frame_timestamp_error_s"] == pytest.approx(0.2)
