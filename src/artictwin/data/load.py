"""Read openDD SQLite databases into tidy tables with units in the column names."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import yaml

from artictwin.data.paths import CONFIGS, INTERIM, RAW

FPS = 30000 / 1001  # 29.97 Hz drone video

COLUMNS = {
    "TIMESTAMP": "time_s",
    "OBJID": "object_id",
    "UTM_X": "x_m",
    "UTM_Y": "y_m",
    "UTM_ANGLE": "heading_rad",
    "V": "speed_mps",
    "ACC": "accel_mps2",
    "ACC_LAT": "accel_lat_mps2",
    "ACC_TAN": "accel_tan_mps2",
    "CLASS": "label",
    "WIDTH": "width_m",
    "LENGTH": "length_m",
    "TRAILER_ID": "trailer_ids",
}
NUMERIC = [new for new in COLUMNS.values() if new not in ("label", "trailer_ids")]

# These are the labels in the files. The openDD web page lists different ones.
LABELS = (
    "Car",
    "Medium Vehicle",
    "Heavy Vehicle",
    "Bus",
    "Trailer",
    "Motorcycle",
    "Bicycle",
    "Pedestrian",
)


def clean_ids(value) -> str | None:
    """Normalise 94, 94.0, "94" and "77672, 77673" to comma-separated integers."""
    if pd.isna(value):
        return None
    return ",".join(str(int(float(part))) for part in str(value).split(","))


def tidy(raw: pd.DataFrame, site: str, recording: str) -> pd.DataFrame:
    """Rename, type-check and identify the rows of one recording."""
    missing = sorted(set(COLUMNS) - set(raw.columns))
    if missing:
        raise ValueError(f"{recording}: missing columns {missing}")
    unknown = sorted(set(raw["CLASS"].dropna()) - set(LABELS))
    if unknown:
        raise ValueError(f"{recording}: unknown labels {unknown}")

    df = raw[list(COLUMNS)].rename(columns=COLUMNS)
    df[NUMERIC] = df[NUMERIC].apply(pd.to_numeric)
    if df[[*NUMERIC, "label"]].isna().any(axis=None):
        raise ValueError(f"{recording}: missing values in required columns")

    df["object_id"] = df["object_id"].astype("int64")
    df["trailer_ids"] = df["trailer_ids"].map(clean_ids).astype("string")
    df["label"] = pd.Categorical(df["label"], categories=LABELS)
    df.insert(0, "frame", (df["time_s"] * FPS).round().astype("int32"))
    df.insert(0, "track_id", f"{recording}_" + df["object_id"].astype(str))
    df.insert(0, "recording", recording)
    df.insert(0, "site", site)
    return df


def read_site(database: Path, site: str) -> pd.DataFrame:
    with closing(sqlite3.connect(database)) as con:
        names = [n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        parts = [tidy(pd.read_sql(f'SELECT * FROM "{n}"', con), site, n) for n in names]
    df = pd.concat(parts, ignore_index=True)
    for column in ("site", "recording", "track_id"):
        df[column] = df[column].astype("category")
    return df


def sites() -> dict:
    return yaml.safe_load((CONFIGS / "sites.yaml").read_text(encoding="utf-8"))


def run() -> None:
    INTERIM.mkdir(parents=True, exist_ok=True)
    for site, config in sites().items():
        database = RAW / site / site / f"trajectories_{site}_v3.sqlite"
        df = read_site(database, site)
        found = df["recording"].nunique()
        if found != config["recordings"]:
            raise ValueError(f"{site}: expected {config['recordings']} recordings, found {found}")
        df.to_parquet(INTERIM / f"{site}_loaded.parquet", index=False)
        print(f"{site}: {found} recordings, {df['track_id'].nunique():,} tracks, {len(df):,} rows")
