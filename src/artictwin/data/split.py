"""Lock which recordings are used for calibration and which are held back for testing.

Whole recordings are split, not vehicles, because vehicles in one recording interact with each other.
The split is written once and then only verified, so it cannot drift after results have been seen.
"""

import random

import pandas as pd
import yaml

from artictwin.data import report
from artictwin.data.paths import CONFIGS, INTERIM

CALIBRATION_SITE, TRANSFER_SITE = "rdb7", "rdb2"
CALIBRATION_SHARE = 0.7
SEED = 20261224
FILE = CONFIGS / "split.yaml"
HEADER = "# Locked data split. Do not edit: see src/artictwin/data/split.py\n"


def recording_number(name: str) -> int:
    return int(name.rsplit("_", 1)[1])


def make_split(recordings: list[str], share: float, seed: int) -> dict[str, list[str]]:
    ordered = sorted(recordings, key=recording_number)
    chosen = set(random.Random(seed).sample(ordered, round(share * len(ordered))))
    return {
        "calibration": [r for r in ordered if r in chosen],
        "test": [r for r in ordered if r not in chosen],
    }


def load_split() -> dict[str, list[str]]:
    """Recordings in each group: calibration, test and transfer."""
    return yaml.safe_load(FILE.read_text(encoding="utf-8"))["groups"]


def summarise(df: pd.DataFrame) -> dict:
    hours = float(df.groupby("recording", observed=True)["time_s"].max().sum()) / 3600
    tracks = df.drop_duplicates("track_id")
    groups = {k: int(v) for k, v in tracks["group"].value_counts().items() if v}
    vehicles = len(tracks) - groups.get("other", 0)
    return {
        "recordings": int(df["recording"].nunique()),
        "hours": round(hours, 2),
        "vehicles_per_hour": round(vehicles / hours),
        "tracks_by_group": groups,
        "pedestrians_and_cyclists": int(tracks["label"].isin(["Pedestrian", "Bicycle"]).sum()),
    }


def run() -> None:
    data = {s: pd.read_parquet(INTERIM / f"{s}_checked.parquet") for s in (CALIBRATION_SITE, TRANSFER_SITE)}
    names = {s: [str(r) for r in df["recording"].unique()] for s, df in data.items()}
    groups = make_split(names[CALIBRATION_SITE], CALIBRATION_SHARE, SEED)
    groups["transfer"] = sorted(names[TRANSFER_SITE], key=recording_number)
    if FILE.exists():
        if load_split() != groups:
            raise ValueError("The locked split does not match the data. Restore configs/split.yaml from git.")
    else:
        content = {"seed": SEED, "calibration_share": CALIBRATION_SHARE, "groups": groups}
        text = yaml.safe_dump(content, sort_keys=False)
        FILE.write_text(HEADER + text, encoding="utf-8", newline="\n")

    results = {}
    for group, recordings in groups.items():
        df = data[TRANSFER_SITE if group == "transfer" else CALIBRATION_SITE]
        results[group] = summarise(df[df["recording"].isin(recordings)])
        print(group, results[group])
    report.save("split_summary", results)
