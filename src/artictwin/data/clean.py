"""Remove false trailers and duplicate tracks, then group vehicles.

In openDD v3 a "Trailer" record repeats the position and size of its towing vehicle with a mirrored
heading, so it says nothing about where the trailer is. The link between the two is still useful: it
shows which vehicles tow something. A towing lorry's box often covers only the cab (about 3 m long).
"""

import numpy as np
import pandas as pd

from artictwin.data import report
from artictwin.data.load import sites
from artictwin.data.paths import INTERIM

LORRY_LABELS = ("Heavy Vehicle", "Bus")
LONG_M = 8.0  # above every plausible car or van
CAB_ONLY_M = 8.0  # a towing lorry shorter than this has no trailer body in its box

COPY_SHARE = 0.95  # share of frames in which a trailer sits exactly on another vehicle
DUPLICATE_DISTANCE_M = 1.0  # two vehicle centres cannot be this close
DUPLICATE_SHARE = 0.5
SAMPLE_FRAMES = 5

PLAUSIBLE_LENGTH_M = {
    "Car": (2.5, 6.0),
    "Medium Vehicle": (4.0, 8.0),
    "Heavy Vehicle": (5.0, 19.0),
    "Bus": (8.0, 19.0),
}


def mirrored_trailers(df: pd.DataFrame) -> set[str]:
    """Trailer tracks that share another vehicle's exact position in almost every frame."""
    key = ["recording", "frame", "x_m", "y_m"]
    trailers = df.loc[df["label"] == "Trailer", [*key, "track_id"]]
    others = df.loc[df["label"] != "Trailer", key].drop_duplicates()
    matched = trailers.merge(others, on=key, how="left", indicator=True)
    share = (matched["_merge"] == "both").groupby(matched["track_id"], observed=True).mean()
    return set(share[share >= COPY_SHARE].index)


def duplicate_tracks(df: pd.DataFrame) -> set[str]:
    """The shorter of any two vehicle tracks that stay on top of each other."""
    vehicles = df[~df["label"].isin(["Trailer", "Pedestrian", "Bicycle"])]
    vehicles = vehicles.loc[
        vehicles["frame"] % SAMPLE_FRAMES == 0, ["recording", "track_id", "frame", "x_m", "y_m"]
    ]
    drop = set()
    for _, g in vehicles.groupby("recording", observed=True):
        g = g.assign(track_id=g["track_id"].astype(str)).drop(columns="recording")
        size = g.groupby("track_id").size()
        pairs = g.merge(g, on="frame", suffixes=("_a", "_b"))
        pairs = pairs[pairs["track_id_a"] < pairs["track_id_b"]]
        close = (
            np.hypot(pairs["x_m_a"] - pairs["x_m_b"], pairs["y_m_a"] - pairs["y_m_b"]) < DUPLICATE_DISTANCE_M
        )
        for (a, b), frames in pairs[close].groupby(["track_id_a", "track_id_b"]).size().items():
            shorter = min((a, b), key=size.get)
            if frames / size[shorter] >= DUPLICATE_SHARE:
                drop.add(shorter)
    return drop


def vehicle_groups(df: pd.DataFrame) -> pd.Series:
    """Group by trailer link and length, because some lorries carry the label "Bus"."""
    lorry = df["label"].isin(LORRY_LABELS)
    towing = df["trailer_ids"].notna()
    conditions = [
        df["label"].isin(["Pedestrian", "Bicycle", "Motorcycle"]),
        df["label"] == "Trailer",
        lorry & towing,
        lorry | (df["length_m"] >= LONG_M),
    ]
    names = ["other", "trailer", "lorry_with_trailer", "large_rigid"]
    return pd.Series(np.select(conditions, names, default="light"), index=df.index, dtype="category")


def suspect_lengths(df: pd.DataFrame) -> pd.Series:
    low = df["label"].map({k: v[0] for k, v in PLAUSIBLE_LENGTH_M.items()}).astype(float)
    high = df["label"].map({k: v[1] for k, v in PLAUSIBLE_LENGTH_M.items()}).astype(float)
    return (df["length_m"] < low) | (df["length_m"] > high)


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    copies, duplicates = mirrored_trailers(df), duplicate_tracks(df)
    first = df.drop_duplicates("track_id")
    towed_by = first[first["trailer_ids"].notna()]["label"].value_counts()
    out = df[~df["track_id"].isin(copies | duplicates)].copy()
    out["group"] = vehicle_groups(out)
    out["cab_only"] = (out["group"] == "lorry_with_trailer") & (out["length_m"] < CAB_ONLY_M)
    out["length_suspect"] = suspect_lengths(out) & ~out["cab_only"]

    tracks = out.drop_duplicates("track_id")
    suspect = tracks.loc[tracks["length_suspect"], "label"].value_counts()
    summary = {
        "tracks_loaded": len(first),
        "trailer_records": int((first["label"] == "Trailer").sum()),
        "trailer_copies_removed": len(copies),
        "genuine_trailers_kept": int((tracks["label"] == "Trailer").sum()),
        "towing_vehicles_by_label": {k: int(v) for k, v in towed_by.items() if v},
        "duplicate_tracks_removed": sorted(duplicates),
        "tracks_kept": len(tracks),
        "groups": {k: int(v) for k, v in tracks["group"].value_counts().items()},
        "cab_only_lorries": int(tracks["cab_only"].sum()),
        "length_suspect_by_label": {k: int(v) for k, v in suspect.items() if v},
    }
    return out, summary


def run() -> None:
    results = {}
    for site in sites():
        out, results[site] = clean(pd.read_parquet(INTERIM / f"{site}_loaded.parquet"))
        out.to_parquet(INTERIM / f"{site}_clean.parquet", index=False)
        print(site, results[site])
    report.save("cleaning", results)
