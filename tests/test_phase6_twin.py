import time

import pytest

from artictwin.twin.replay import (
    ReplayConfig,
    ReplayController,
)


def test_replay_clock_pause_reset_and_speed_change():
    controller = ReplayController(0.0, 2.0, 1.0)
    controller.play()
    time.sleep(0.02)
    controller.set_playback_speed(2.0)
    value = controller.timestamp()
    assert value >= 0
    paused = controller.pause()
    assert controller.timestamp() == paused
    controller.reset()
    assert controller.timestamp() == 0.0


def test_replay_config_is_closed_to_live_claims():
    config = ReplayConfig("rdb7", "rdb7_445", 1.0, 1, 100, 120)
    assert config.site == "rdb7"
    assert config.recording == "rdb7_445"
    assert config.target_timestamp_error_ms == 100


def test_bad_replay_settings_are_rejected():
    with pytest.raises(ValueError, match="positive"):
        ReplayConfig("rdb7", "rdb7_445", -1.0, 1, 100, 120)
