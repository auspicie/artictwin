import pytest

from artictwin.sim.calibrate import ABSOLUTE_SCALES, SCALES, error
from artictwin.sim.validate import judge, rules

REAL = {"flow_E": 100.0, "flow_N": 50.0, "critical_gap_light": 4.0}
MARKS = {
    "flow_per_entry": {"limit": 0.15, "unit": "relative"},
    "critical_gap_light": {"limit": 0.5, "unit": "seconds"},
}


def test_every_entry_is_judged_on_the_average_of_all_seeds():
    runs = [
        {"flow_E": 80.0, "flow_N": 40.0, "critical_gap_light": 4.9},
        {"flow_E": 110.0, "flow_N": 44.0, "critical_gap_light": 3.9},
    ]
    checks = judge(REAL, runs, MARKS)
    assert {k: c["passed"] for k, c in checks.items()} == {
        "flow_E": True,  # 95, 5% low
        "flow_N": False,  # 42, 16% low
        "critical_gap_light": True,  # 4.4, 0.4 s high
    }


def test_calibration_error_is_zero_only_for_a_perfect_match():
    real = dict.fromkeys([*SCALES, *ABSOLUTE_SCALES], 2.0)
    assert error(real, real) == 0
    assert error(real | {"entry_time_light": 2.1}, real) == pytest.approx((1 / 13) ** 0.5)
    assert error(real | {"critical_gap_long": float("nan")}, real) > 2


def test_validation_seeds_were_not_used_for_calibration():
    from artictwin.sim.calibrate import CHOICE_SEEDS, SEARCH_SEED

    assert not set(rules()["seeds"]) & {SEARCH_SEED, *CHOICE_SEEDS}
