import numpy as np
import pandas as pd
import pytest

from artictwin.data.gaps import critical_gap, deciding, judge_gaps


def circulating(*times, trailer_at=()):
    return pd.DataFrame(
        {
            "recording": "r1",
            "arm": "E",
            "pass_s": times,
            "group": ["lorry_with_trailer" if t in trailer_at else "light" for t in times],
        }
    )


def entering(*rows):
    df = pd.DataFrame(rows, columns=["track_id", "upstream_front_s", "arrive_s", "entry_s", "merge_s"])
    return df.assign(recording="r1", entry_arm="E", group="light")


def test_hand_worked_example():
    """Circulating cars pass at 10, 12, 15 and 21 s.

    Car a arrives at 9 s and merges at 16 s. It waits through the gaps 10-12 (2 s) and 12-15 (3 s), so its
    longest rejected gap is 3 s, and it accepts 15-21 (6 s). Car b was queued behind it and merges at 18.5 s
    in the same gap, so it only gives a follow-up time of 2.5 s.
    """
    gaps = judge_gaps(entering(("a", 8, 9, 15, 16), ("b", 11, 15.5, 17.5, 18.5)), circulating(10, 12, 15, 21))
    a, b = gaps.to_dict("records")
    assert (a["accepted_s"], a["longest_rejected_s"], a["rejected_count"]) == (6, 3, 2)
    assert b["follow_up_s"] == 2.5 and not b["first_in_gap"]
    assert deciding(gaps)["track_id"].tolist() == ["a"]


def test_gap_already_running_on_arrival_is_not_counted_as_rejected():
    gaps = judge_gaps(entering(("a", 10, 11, 15, 16)), circulating(10, 12, 15, 21))
    assert gaps.loc[0, "longest_rejected_s"] == 3 and gaps.loc[0, "rejected_count"] == 1


def test_gaps_behind_a_trailer_are_left_out():
    waiting = entering(("a", 8, 9, 15, 16))
    rejected = judge_gaps(waiting, circulating(10, 12, 15, 21, trailer_at=(12,)))
    assert rejected.loc[0, "longest_rejected_s"] == 2
    accepted = judge_gaps(waiting, circulating(10, 12, 15, 21, trailer_at=(15,)))
    assert deciding(accepted).empty


def simulate_drivers(count, true_median, mean_gap, rng):
    """Drivers arrive at random moments and take the first gap, or part of a gap, that is long enough."""
    critical = rng.lognormal(np.log(true_median), 0.22, count)
    accepted, rejected = np.empty(count), np.full(count, np.nan)
    for n, needed in enumerate(critical):
        gaps = 1 + rng.exponential(mean_gap - 1, 500)
        remaining = gaps[0] * rng.uniform()
        if remaining > needed:
            accepted[n] = gaps[0]
            continue
        taken = 1 + int(np.argmax(gaps[1:] > needed))
        accepted[n] = gaps[taken]
        if taken > 1:
            rejected[n] = gaps[1:taken].max()
    return critical, accepted, rejected


@pytest.mark.parametrize("mean_gap", [6, 12])
@pytest.mark.parametrize("true_median", [3.5, 5.0])
def test_critical_gap_recovers_a_known_value(mean_gap, true_median):
    critical, accepted, rejected = simulate_drivers(3000, true_median, mean_gap, np.random.default_rng(1))
    mean, sd = critical_gap(accepted, rejected)
    assert mean == pytest.approx(critical.mean(), abs=0.2)
    assert sd == pytest.approx(critical.std(), abs=0.2)

    waited = ~np.isnan(rejected)
    assert critical_gap(accepted[waited], rejected[waited])[0] > critical.mean() + 0.3
