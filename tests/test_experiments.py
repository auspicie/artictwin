import math

import pytest

from artictwin.marl.experiments import (
    bootstrap_confidence_interval,
    paired_difference_interval,
    run_experiment,
)


def test_bootstrap_is_deterministic():
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert bootstrap_confidence_interval(values, 7) == bootstrap_confidence_interval(values, 7)
    low, high = bootstrap_confidence_interval(values, 7)
    assert low <= 3.0 <= high


def test_bootstrap_rejects_empty_and_nan():
    with pytest.raises(ValueError, match="empty"):
        bootstrap_confidence_interval([])
    with pytest.raises(ValueError, match="finite"):
        bootstrap_confidence_interval([1.0, math.nan])


def test_fixed_policy_experiment_runs_all_seeds_and_policies():
    report = run_experiment()
    assert report["seeds"] == [202701, 202702, 202703, 202704, 202705]
    assert set(report["policies"]) == {
        "slow",
        "maintain",
        "target",
        "svo_0",
        "svo_45",
        "svo_90",
    }
    assert len(report["rows"]) == 30


def test_paired_difference_requires_matching_seeds():
    with pytest.raises(ValueError, match="same length"):
        paired_difference_interval([1.0], [1.0, 2.0])
    low, high = paired_difference_interval([1.0, 2.0, 3.0], [2.0, 3.0, 4.0], 4)
    assert low == pytest.approx(1.0)
    assert high == pytest.approx(1.0)
