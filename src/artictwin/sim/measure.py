"""Measure driver behaviour with the same code for real and simulated vehicles."""

from dataclasses import replace

import numpy as np
import pandas as pd

from artictwin.data.gaps import critical_gap, deciding, judge_gaps
from artictwin.data.geometry import Roundabout
from artictwin.data.passages import describe_site
from artictwin.data.paths import INTERIM
from artictwin.data.traffic import headways

STOPPED_MPS = 0.5


def behaviour(vehicles: pd.DataFrame, passes: pd.DataFrame, hours: float) -> dict[str, float]:
    """The measures named in configs/validation.yaml. Speeds in m/s, times in seconds."""
    long = vehicles["group"] != "light"
    entered = vehicles[vehicles["entry_arm"].notna()]
    gaps = judge_gaps(vehicles, passes)
    result = {f"flow_{arm}": n / hours for arm, n in entered["entry_arm"].value_counts().sort_index().items()}
    entry_time = vehicles["merge_s"] - vehicles["upstream_front_s"]
    ring_speed = vehicles["ring_speed_mps"].where(vehicles["status"] == "complete")
    for name, chosen in (("light", ~long), ("long", long)):
        result[f"upstream_speed_{name}"] = vehicles.loc[chosen, "upstream_speed_mps"].mean()
        result[f"entry_speed_{name}"] = vehicles.loc[chosen, "entry_speed_mps"].mean()
        result[f"ring_speed_{name}"] = ring_speed[chosen].mean()
        result[f"entry_time_{name}"] = entry_time[chosen].mean()
        drivers = deciding(gaps[(gaps["group"] != "light") == (name == "long")])
        offered = drivers["accepted_s"].to_numpy(), drivers["longest_rejected_s"].to_numpy()
        enough = drivers["longest_rejected_s"].notna().sum() >= 5
        result[f"critical_gap_{name}"] = critical_gap(*offered)[0] if enough else np.nan
        if name == "light":
            result["accepted_gap_median_light"] = drivers["accepted_s"].median()
    light = entered[entered["group"] == "light"]
    result["stopped_share_light"] = (light["min_speed_at_line_mps"] < STOPPED_MPS).mean()
    follows = headways(vehicles)
    result["headway_light"] = follows.loc[follows["group"] == "light", "headway_s"].median()
    result["follow_up_light"] = gaps.loc[gaps["group"] == "light", "follow_up_s"].median()
    return {k: float(v) for k, v in result.items()}


def real_behaviour(site_name: str, recordings: list[str]) -> dict[str, float]:
    vehicles, passes = (
        d[d["recording"].isin(recordings)]
        for d in (pd.read_parquet(INTERIM / f"{site_name}_{part}.parquet") for part in ("vehicles", "passes"))
    )
    times = pd.read_parquet(INTERIM / f"{site_name}_checked.parquet", columns=["recording", "time_s"])
    times = times[times["recording"].isin(recordings)]
    hours = times.groupby("recording", observed=True)["time_s"].max().sum() / 3600
    return behaviour(vehicles, passes, hours)


def simulated_behaviour(tracks: pd.DataFrame, windows: pd.DataFrame, site: Roundabout) -> dict[str, float]:
    # The simulated network is centred on the roundabout.
    vehicles, passes = describe_site(tracks, replace(site, centre=(0.0, 0.0)))
    return behaviour(vehicles, passes, float(windows["end_s"].sum()) / 3600)
