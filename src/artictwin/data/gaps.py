"""Which gaps drivers accept and reject at the give-way line. Definitions are in docs/measurements.md."""

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr

from artictwin.data import report
from artictwin.data.paths import INTERIM
from artictwin.data.split import CALIBRATION_SITE, TRANSFER_SITE, load_split

MIN_DRIVERS = 30  # who rejected at least one gap
RESAMPLES = 300
SEED = 20261224
OPEN_GAP_S = 60.0  # stands in for a gap with no following vehicle; far beyond any critical gap
SMALLEST_S = 0.1


def judge_gaps(vehicles: pd.DataFrame, passes: pd.DataFrame) -> pd.DataFrame:
    """One row per entering vehicle: the gap it accepted and the longest whole gap it rejected."""
    rows = []
    entering = vehicles.dropna(subset=["entry_arm", "merge_s"])
    lanes = {k: g.sort_values("pass_s") for k, g in passes.groupby(["recording", "arm"], observed=True)}
    for key, queue in entering.groupby(["recording", "entry_arm"], observed=True):
        lane = lanes.get(key)
        times = lane["pass_s"].to_numpy() if lane is not None else np.array([])
        behind_trailer = (
            (lane["group"] == "lorry_with_trailer").to_numpy() if lane is not None else np.array([], bool)
        )
        previous = None
        for v in queue.sort_values("merge_s").itertuples():
            ahead_entered = previous.entry_s if previous is not None else -np.inf
            at_line = max(v.arrive_s, ahead_entered)
            following = int(np.searchsorted(times, v.merge_s))
            waiting_from = int(np.searchsorted(times, at_line))
            rejected = np.diff(times[waiting_from:following])
            usable = ~behind_trailer[waiting_from:following][:-1]
            same_gap = previous is not None and int(np.searchsorted(times, previous.merge_s)) == following
            rows.append(
                {
                    "recording": key[0],
                    "arm": key[1],
                    "track_id": v.track_id,
                    "group": v.group,
                    "at_line_s": at_line,
                    "merge_s": v.merge_s,
                    "first_in_gap": not same_gap,
                    "accepted_s": times[following] - times[following - 1]
                    if 0 < following < len(times)
                    else np.nan,
                    "accepted_behind_trailer": bool(following > 0 and behind_trailer[following - 1]),
                    "rejected_count": int(usable.sum()),
                    "longest_rejected_s": float(rejected[usable].max()) if usable.any() else np.nan,
                    "follow_up_s": v.merge_s - previous.merge_s
                    if same_gap
                    and v.upstream_front_s <= previous.entry_s
                    and previous.group != "lorry_with_trailer"
                    else np.nan,
                }
            )
            previous = v
    return pd.DataFrame(rows)


def deciding(gaps: pd.DataFrame) -> pd.DataFrame:
    """Drivers who chose a gap themselves, whether or not they rejected one first."""
    return gaps[gaps["first_in_gap"] & ~gaps["accepted_behind_trailer"]]


def critical_gap(accepted: np.ndarray, rejected: np.ndarray) -> tuple[float, float]:
    """Mean and standard deviation of the critical gap, by maximum likelihood.

    Drivers who rejected nothing must be included, with no lower limit. Leaving them out keeps mostly
    cautious drivers and overestimates the critical gap (see tests/test_gaps.py).
    """
    accepted = np.where(np.isnan(accepted), OPEN_GAP_S, accepted)
    # A driver who accepts less than they rejected is inconsistent. The usual treatment is to set the
    # rejected gap just below the accepted one.
    rejected = np.where(np.isnan(rejected), 0.0, np.minimum(rejected, accepted - 0.01))
    low = np.log(np.maximum(rejected, 1e-9))
    high = np.log(np.maximum(accepted, 2 * SMALLEST_S))

    def loss(p):
        spread = np.exp(p[1])
        return -np.log(np.maximum(ndtr((high - p[0]) / spread) - ndtr((low - p[0]) / spread), 1e-12)).sum()

    start = [np.log(4.0), np.log(0.3)]
    mu, log_sigma = minimize(loss, start, method="Nelder-Mead").x
    variance = np.exp(log_sigma) ** 2
    mean = float(np.exp(mu + variance / 2))
    return mean, mean * float(np.sqrt(np.exp(variance) - 1))


def estimate(drivers: pd.DataFrame, rng: np.random.Generator) -> dict:
    """Critical gap with a 95% interval from resampling whole recordings."""
    rejecting = int(drivers["longest_rejected_s"].notna().sum())
    result = {
        "drivers": len(drivers),
        "drivers_who_rejected": rejecting,
        "rejected_gaps": int(drivers["rejected_count"].sum()),
        "reliable": rejecting >= MIN_DRIVERS,
    }
    if rejecting < 5:
        return result
    a, r = drivers["accepted_s"].to_numpy(), drivers["longest_rejected_s"].to_numpy()
    mean, sd = critical_gap(a, r)
    members = list(drivers.groupby("recording", observed=True).indices.values())
    samples = []
    for _ in range(RESAMPLES):
        chosen = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        samples.append(critical_gap(a[chosen], r[chosen])[0])
    low, high = np.percentile(samples, [2.5, 97.5])
    return result | {
        "inconsistent_percent": round(100 * float((r >= a).sum()) / rejecting, 1),
        "critical_gap_mean_s": round(mean, 2),
        "critical_gap_sd_s": round(sd, 2),
        "critical_gap_95_interval_s": [round(float(low), 2), round(float(high), 2)],
    }


def run() -> None:
    results = {}
    for name, recordings in load_split().items():
        site = TRANSFER_SITE if name == "transfer" else CALIBRATION_SITE
        vehicles, passes = (
            d[d["recording"].isin(recordings)]
            for d in (pd.read_parquet(INTERIM / f"{site}_{part}.parquet") for part in ("vehicles", "passes"))
        )
        gaps = judge_gaps(vehicles, passes)
        gaps.to_parquet(INTERIM / f"{name}_gaps.parquet", index=False)
        long = gaps["group"].isin(["large_rigid", "lorry_with_trailer"])
        parts = {k: gaps[gaps["group"] == k] for k in ("light", "large_rigid", "lorry_with_trailer")}
        parts["all_long_vehicles"] = gaps[long]
        rng = np.random.default_rng(SEED)
        results[name] = {}
        for group, g in parts.items():
            follow_up = g["follow_up_s"].dropna()
            results[name][group] = {
                "vehicles": len(g),
                **estimate(deciding(g), rng),
                "follow_up_n": len(follow_up),
                "follow_up_median_s": round(float(follow_up.median()), 2) if len(follow_up) else None,
            }
            print(name, group, results[name][group])
    report.save("gaps", results)
