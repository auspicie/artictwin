"""Flows, routes, speeds and following distances. Definitions are in docs/measurements.md."""

import numpy as np
import pandas as pd

from artictwin.data import report
from artictwin.data.geometry import Roundabout, load_roundabout, wrap
from artictwin.data.paths import INTERIM
from artictwin.data.split import CALIBRATION_SITE, TRANSFER_SITE, load_split

FOLLOWING_MAX_S = 6.0
STATIONARY_MPS = 0.3
QUEUE_MAX_GAP_M = 10.0
QUEUE_SAMPLE_FRAMES = 15
SLIP_LANE_MIN_VEHICLES = 10  # fewer than this is stray tracks, not a route


def summary(values: pd.Series) -> dict:
    values = values.dropna()
    if values.empty:
        return {"n": 0}
    low, middle, high = np.percentile(values, [15, 50, 85])
    return {
        "n": len(values),
        "mean": round(float(values.mean()), 2),
        "p15": round(float(low), 2),
        "median": round(float(middle), 2),
        "p85": round(float(high), 2),
    }


def by_group(vehicles: pd.DataFrame, column: str) -> dict:
    return {group: summary(g[column]) for group, g in vehicles.groupby("group", observed=True)}


def headways(vehicles: pd.DataFrame) -> pd.DataFrame:
    """Each vehicle's time headway and net gap to the vehicle ahead at the upstream line.

    Vehicles are ordered by entry, so one that was not seen at the line breaks the chain
    instead of making its follower look further behind.
    """
    v = vehicles.dropna(subset=["entry_arm"]).sort_values("entry_s")
    lanes = v.groupby(["recording", "entry_arm"], observed=True)
    v = v.assign(
        headway_s=v["upstream_front_s"] - lanes["upstream_front_s"].shift(),
        net_gap_s=v["upstream_front_s"] - lanes["upstream_rear_s"].shift(),
        leader_group=lanes["group"].shift(),
    )
    v = v[v["headway_s"].between(0, FOLLOWING_MAX_S, inclusive="neither")]
    return v.assign(net_gap_s=v["net_gap_s"].where(v["leader_group"] != "lorry_with_trailer"))


def queue_spacing(df: pd.DataFrame, vehicles: pd.DataFrame, site: Roundabout) -> pd.DataFrame:
    """Median distance from each queued vehicle to the stationary vehicle ahead of it."""
    entries = vehicles.dropna(subset=["entry_arm"])[["track_id", "entry_arm", "entry_s"]]
    d = df[(df["speed_mps"] < STATIONARY_MPS) & (df["frame"] % QUEUE_SAMPLE_FRAMES == 0)]
    d = d.astype({"track_id": str}).merge(entries, on="track_id")
    d = d[d["time_s"] < d["entry_s"]]
    ahead = np.c_[np.cos(d["heading_rad"]), np.sin(d["heading_rad"])] * d[["length_m"]].to_numpy() / 2
    d[["front_x", "front_y"]] = d[["x_m", "y_m"]].to_numpy() + ahead
    d[["rear_x", "rear_y"]] = d[["x_m", "y_m"]].to_numpy() - ahead
    d["distance_m"] = np.hypot(d["front_x"] - site.centre[0], d["front_y"] - site.centre[1])
    d = d.sort_values("distance_m")
    lanes = d.groupby(["recording", "frame", "entry_arm"], observed=True)
    d["spacing_m"] = np.hypot(d["front_x"] - lanes["rear_x"].shift(), d["front_y"] - lanes["rear_y"].shift())
    d = d[(lanes["group"].shift() != "lorry_with_trailer") & (d["spacing_m"] < QUEUE_MAX_GAP_M)]
    return d.groupby("track_id").agg(group=("group", "first"), spacing_m=("spacing_m", "median"))


def slip_lane_route(df: pd.DataFrame, vehicles: pd.DataFrame, site: Roundabout) -> pd.Series:
    """Name the arms that slip lane traffic comes from and goes to, using its first and last positions."""
    ids = set(vehicles.loc[vehicles["status"] == "bypass", "track_id"])
    if not ids:
        return pd.Series(dtype=str)
    tracks = df[df["track_id"].isin(ids)].sort_values("frame").groupby("track_id", observed=True)

    def arm(points: pd.DataFrame) -> pd.Series:
        angle = np.degrees(np.arctan2(points["y_m"] - site.centre[1], points["x_m"] - site.centre[0]))
        middle = {a.name: a.exit_deg + wrap(a.entry_deg - a.exit_deg) / 2 for a in site.arms}
        return angle.map(lambda value: min(middle, key=lambda name: abs(wrap(value - middle[name]))))

    return arm(tracks[["x_m", "y_m"]].first()) + " to " + arm(tracks[["x_m", "y_m"]].last())


def measure(df: pd.DataFrame, vehicles: pd.DataFrame, site: Roundabout) -> dict:
    hours = float(df.groupby("recording", observed=True)["time_s"].max().sum()) / 3600
    entered = vehicles.dropna(subset=["entry_arm"])
    complete = entered[entered["status"] == "complete"].dropna(subset=["exit_arm"])
    following = headways(vehicles)
    counts = vehicles["status"].value_counts()
    slip = slip_lane_route(df, vehicles, site).value_counts()
    slip = slip[slip >= SLIP_LANE_MIN_VEHICLES]
    flows = entered.groupby(["entry_arm", "group"], observed=True).size().unstack(fill_value=0)
    routes = pd.crosstab(complete["entry_arm"], complete["exit_arm"])
    return {
        "hours": round(hours, 2),
        "balance": {
            "entered": len(entered),
            "already_inside_at_start": int(counts.get("began_inside", 0)),
            "left": int(vehicles["exit_arm"].notna().sum()),
            "still_inside_at_end": int(counts.get("ended_inside", 0)),
        },
        "flow_per_hour": {
            arm: {k: round(float(v) / hours, 1) for k, v in row.items()} for arm, row in flows.iterrows()
        },
        "slip_lane_per_hour": {k: round(float(v) / hours, 1) for k, v in slip.items()},
        "routes": {
            arm: {"n": int(row.sum()), **{k: round(float(v / row.sum()), 3) for k, v in row.items()}}
            for arm, row in routes.iterrows()
        },
        "upstream_speed_mps": by_group(vehicles, "upstream_speed_mps"),
        "entry_speed_mps": by_group(vehicles, "entry_speed_mps"),
        "ring_speed_mps": by_group(complete, "ring_speed_mps"),
        "headway_s": by_group(following, "headway_s"),
        "net_gap_s": by_group(following, "net_gap_s"),
        "queue_spacing_m": by_group(queue_spacing(df, vehicles, site), "spacing_m"),
    }


def run() -> None:
    results = {}
    for name, recordings in load_split().items():
        site = TRANSFER_SITE if name == "transfer" else CALIBRATION_SITE
        df = pd.read_parquet(INTERIM / f"{site}_checked.parquet")
        vehicles = pd.read_parquet(INTERIM / f"{site}_vehicles.parquet")
        df, vehicles = (d[d["recording"].isin(recordings)] for d in (df, vehicles))
        results[name] = {"site": site, **measure(df, vehicles, load_roundabout(site))}
        balance = results[name]["balance"]
        if (
            balance["entered"] + balance["already_inside_at_start"]
            != balance["left"] + balance["still_inside_at_end"]
        ):
            raise ValueError(f"{name}: vehicles entering and leaving do not balance: {balance}")
        print(name, results[name])
    report.save("traffic", results)
