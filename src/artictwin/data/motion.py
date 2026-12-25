"""Check that each track moves like a real vehicle, and exclude clear tracking faults."""

import numpy as np
import pandas as pd

from artictwin.data import report
from artictwin.data.load import FPS, sites
from artictwin.data.paths import INTERIM

WINDOW = 8  # frames either side, so speed and direction are measured over about half a second
MIN_MOVE_M = 1.0  # direction of travel is undefined for a vehicle that is barely moving

# A track is excluded if a check is above its limit (below it, for duration).
# The limits sit well outside normal variation at both sites, so they catch faults, not unusual driving.
LIMITS = {
    "duration_s": 2.0,
    "missing_frames": 0,
    "position_jump_m": 0.5,
    "speed_error_mps": 0.5,
    "heading_error_deg": 10.0,
    "peak_accel_mps2": 8.0,
}


def track_checks(df: pd.DataFrame) -> pd.DataFrame:
    """One row per track with its worst jump, typical speed error and so on."""
    d = df[["track_id", "group", "frame", "x_m", "y_m", "heading_rad", "speed_mps", "accel_tan_mps2"]].copy()
    d["track_id"] = d["track_id"].astype("category").cat.remove_unused_categories()
    d = d.sort_values(["track_id", "frame"], kind="stable")
    tracks = d.groupby("track_id", observed=True)

    dx = tracks["x_m"].shift(-WINDOW) - tracks["x_m"].shift(WINDOW)
    dy = tracks["y_m"].shift(-WINDOW) - tracks["y_m"].shift(WINDOW)
    seconds = (tracks["frame"].shift(-WINDOW) - tracks["frame"].shift(WINDOW)) / FPS
    moved = np.hypot(dx, dy)
    d["speed_error_mps"] = (moved / seconds - d["speed_mps"]).abs()
    turn = np.angle(np.exp(1j * (np.arctan2(dy, dx) - d["heading_rad"]).to_numpy()))
    d["heading_error_deg"] = np.where(moved > MIN_MOVE_M, np.degrees(np.abs(turn)), np.nan)

    frames = tracks["frame"].diff()
    step = np.hypot(tracks["x_m"].diff(), tracks["y_m"].diff())
    d["position_jump_m"] = (step - d["speed_mps"] * frames / FPS).abs()
    d["missing_frames"] = frames - 1
    d["peak_accel_mps2"] = d["accel_tan_mps2"].abs()

    tracks = d.groupby("track_id", observed=True)
    return pd.DataFrame(
        {
            "group": tracks["group"].first(),
            "duration_s": (tracks["frame"].max() - tracks["frame"].min()) / FPS,
            "missing_frames": tracks["missing_frames"].sum(),
            "position_jump_m": tracks["position_jump_m"].max(),
            "speed_error_mps": tracks["speed_error_mps"].median(),
            "heading_error_deg": tracks["heading_error_deg"].median(),
            "peak_accel_mps2": tracks["peak_accel_mps2"].max(),
        }
    )


def failures(checks: pd.DataFrame) -> pd.DataFrame:
    """True where a track fails a check. A track can fail more than one."""
    failed = {name: checks[name] > limit for name, limit in LIMITS.items() if name != "duration_s"}
    return pd.DataFrame({"duration_s": checks["duration_s"] < LIMITS["duration_s"], **failed})


def run() -> None:
    results = {}
    for site in sites():
        df = pd.read_parquet(INTERIM / f"{site}_clean.parquet")
        vehicles = df[~df["label"].isin(["Pedestrian", "Bicycle"])]
        checks = track_checks(vehicles)
        failed = failures(checks)
        excluded = failed.any(axis=1)
        reasons = failed[excluded].apply(lambda row: ", ".join(row.index[row]), axis=1)
        by_group = checks["group"].astype(str)
        results[site] = {
            "limits": LIMITS,
            "vehicle_tracks": len(checks),
            "excluded": int(excluded.sum()),
            "excluded_percent": round(100 * float(excluded.mean()), 2),
            "failures_by_check": {k: int(v) for k, v in failed.sum().items()},
            "excluded_by_group": {k: int(v) for k, v in by_group[excluded].value_counts().items()},
            "median_speed_error_mps": round(float(checks["speed_error_mps"].median()), 3),
            "median_heading_error_deg": {
                k: round(float(v), 1)
                for k, v in checks.groupby(by_group)["heading_error_deg"].median().items()
            },
            "excluded_tracks": reasons.rename(index=str).to_dict(),
        }
        keep = df[~df["track_id"].isin(set(checks.index[excluded]))]
        keep.to_parquet(INTERIM / f"{site}_checked.parquet", index=False)
        print(site, {k: v for k, v in results[site].items() if k not in ("excluded_tracks", "limits")})
    report.save("motion_checks", results)
