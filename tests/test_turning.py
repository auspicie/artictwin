import math

import pytest

from artictwin.vehicle.turning import turning_report


def test_turning_report_obeys_full_lock_limit():
    report = turning_report(
        steering_deg=20,
        speed_mps=5,
        duration_s=2,
        dt_s=0.05,
    )
    assert report.tractor_radius_m == pytest.approx(3.8 / math.tan(math.radians(20)))
    assert report.maximum_trailer_angle_rad < math.pi
    assert report.body_overlap is False


def test_right_and_left_envelopes_are_symmetric():
    report = turning_report(20, 5, 2, 0.05)
    assert report.left_radius_m == pytest.approx(report.right_radius_m, rel=0.02)


def test_turning_report_rejects_an_impossible_angle():
    with pytest.raises(ValueError, match="steering_deg"):
        turning_report(steering_deg=36)
