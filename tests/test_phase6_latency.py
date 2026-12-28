import pytest

from artictwin.twin.latency import percentile, replay_latency, summarize_latency, time_ms


def test_percentile_checks():
    assert percentile([1.0, 2.0, 3.0, 4.0], 50) == 2.5
    with pytest.raises(ValueError, match="percentile"):
        percentile([1.0], 101)
    with pytest.raises(ValueError, match="empty"):
        percentile([], 50)


def test_replay_latency_requires_matching_nonempty_lists():
    mean, p95 = replay_latency([100.0, 110.0], [102.0, 108.0])
    assert mean == 2.0
    assert p95 >= mean
    with pytest.raises(ValueError, match="same"):
        replay_latency([100.0], [])
    with pytest.raises(ValueError, match="non-zero"):
        replay_latency([], [])


def test_latency_summary_is_reportable():
    summary = summarize_latency([1.0, 2.0], [10.0, 20.0], [5.0, 7.0])
    assert summary.samples == 2
    assert summary.replay_error_ms == 1.5
    assert summary.replay_error_p95_ms == 1.95
    assert summary.frame_load_ms == 15.0
    assert summary.render_ms == 6.0
    assert summary.render_p95_ms == pytest.approx(6.9)


def test_time_ms_returns_a_value_and_elapsed_time():
    value, elapsed = time_ms(lambda: 4)
    assert value == 4
    assert elapsed >= 0


def test_phase6_timestamp_target_is_recorded():
    summary = summarize_latency([29.7] * 100, [17.3] * 100, [19.5] * 100)
    assert summary.replay_error_ms < 100
