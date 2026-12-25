import numpy as np
import pytest

from artictwin.data.geometry import Lane, Roundabout, build_roundabout, wrap
from artictwin.data.passages import describe_track

LANE_R, GIVE_WAY_R = 17.0, 20.0


def on_circle(radius, degrees):
    a = np.radians(degrees)
    return np.c_[radius * np.cos(a), radius * np.sin(a)]


def four_arm_lanes():
    """Arms at 0, 90, 180 and 270 degrees. Exits leave 15 degrees before each arm, entries join 15 after."""
    lanes = {}
    for k in range(4):
        arm = 90 * k
        lanes[k] = Lane(on_circle(LANE_R, np.linspace(arm - 15, arm + 15, 9)), (4 + k,))
        lanes[4 + k] = Lane(
            on_circle(LANE_R, np.linspace(arm + 15, arm + 75, 9)), ((k + 1) % 4, 12 + (k + 1) % 4)
        )
        lanes[8 + k] = Lane(np.vstack([on_circle(60, [arm + 3]), on_circle(LANE_R, [arm + 15])]), (4 + k,))
        lanes[12 + k] = Lane(np.vstack([on_circle(LANE_R, [arm - 15]), on_circle(60, [arm - 3])]), ())
    return lanes


@pytest.fixture
def site() -> Roundabout:
    return build_roundabout(four_arm_lanes(), [on_circle(GIVE_WAY_R, np.arange(0, 40, 5))])


def drive(site, entry, exit_, length=4.0, speed=8.0):
    """Follow entry lane, ring and exit lane at constant speed. entry and exit_ are arm numbers."""
    turn = (exit_ - entry) % 4 or 4
    ring = on_circle(LANE_R, np.linspace(90 * entry + 15, 90 * (entry + turn) - 15, 200))
    path = np.vstack([on_circle(60, [90 * entry + 3]), ring, on_circle(60, [90 * exit_ - 3])])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    t = np.arange(0, s[-1] / speed, 0.05)
    x, y = (np.interp(t * speed, s, path[:, i]) for i in (0, 1))
    heading = np.arctan2(np.gradient(y), np.gradient(x))
    return t, x, y, heading, np.full_like(t, speed), length


def test_geometry_is_recovered_from_the_lane_map(site):
    assert site.centre == pytest.approx((0, 0), abs=1e-6)
    assert site.lane_radius_m == pytest.approx(LANE_R)
    assert [a.name for a in site.arms] == ["E", "N", "W", "S"]
    for k, arm in enumerate(site.arms):
        assert wrap(arm.merge_deg - (90 * k + 15)) == pytest.approx(0, abs=1e-6)
        assert wrap(arm.exit_deg - 90 * k) < 0 < wrap(arm.entry_deg - 90 * k)


@pytest.mark.parametrize(
    ("exit_", "exit_name", "passed"),
    [(1, "N", []), (2, "W", ["N"]), (3, "S", ["N", "W"]), (0, "E", ["N", "W", "S"])],
)
def test_route_and_conflicting_entries(site, exit_, exit_name, passed):
    row, passes = describe_track(*drive(site, 0, exit_), site)
    assert (row["status"], row["entry_arm"], row["exit_arm"]) == ("complete", "E", exit_name)
    assert [p["arm"] for p in sorted(passes, key=lambda p: p["pass_s"])] == passed


def test_entry_is_timed_at_the_front_of_the_vehicle(site):
    car, _ = describe_track(*drive(site, 0, 2, length=4.0), site)
    lorry, _ = describe_track(*drive(site, 0, 2, length=12.0), site)
    assert car["entry_s"] - lorry["entry_s"] == pytest.approx(4.0 / 8.0, abs=0.06)


def test_tracks_cut_by_the_recording_are_labelled(site):
    *series, length = drive(site, 0, 2)
    middle = len(series[0]) // 2
    assert describe_track(*(c[middle:] for c in series), length, site)[0]["status"] == "began_inside"
    assert describe_track(*(c[:middle] for c in series), length, site)[0]["status"] == "ended_inside"


def test_vehicle_that_has_only_just_reached_the_ring_is_not_complete(site):
    *series, length = drive(site, 0, 2)
    front_over_line = int(np.argmax(np.hypot(series[1], series[2]) < GIVE_WAY_R + length / 2 - 0.5))
    row, _ = describe_track(*(c[: front_over_line + 1] for c in series), length, site)
    assert row["status"] == "ended_inside" and row["entry_arm"] == "E" and "exit_s" not in row


def test_slip_lane_vehicle_is_a_bypass(site):
    a = np.radians(np.linspace(0, 90, 100))
    r = np.linspace(-1, 1, 100) ** 2 * 25 + 28
    x, y = r * np.cos(a), r * np.sin(a)
    heading = np.arctan2(np.gradient(y), np.gradient(x))
    row, passes = describe_track(np.arange(100) / 10, x, y, heading, np.full(100, 5.0), 4.0, site)
    assert row["status"] == "bypass" and passes == []
