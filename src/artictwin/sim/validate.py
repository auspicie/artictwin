"""Test the calibrated simulation against the pass marks in configs/validation.yaml."""

import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import yaml

from artictwin.data.geometry import load_roundabout
from artictwin.data.paths import CONFIGS
from artictwin.data.report import save
from artictwin.data.split import CALIBRATION_SITE, TRANSFER_SITE, load_split
from artictwin.sim.calibrate import WORKERS, load_drivers
from artictwin.sim.demand import make_demand
from artictwin.sim.measure import real_behaviour, simulated_behaviour
from artictwin.sim.simulate import simulate

SAFETY = ("collisions", "emergency_braking", "not_inserted", "held_back_by_queue")
_demand: dict = {}


def site_of(group: str) -> str:
    return TRANSFER_SITE if group == "transfer" else CALIBRATION_SITE


def rules() -> dict:
    return yaml.safe_load((CONFIGS / "validation.yaml").read_text(encoding="utf-8"))


def one_run(group: str, seed: int) -> dict[str, float]:
    site = site_of(group)
    if group not in _demand:
        _demand[group] = make_demand(site, load_split()[group])
    demand, windows, _ = _demand[group]
    with tempfile.TemporaryDirectory() as folder:
        tracks, safety = simulate(site, demand, windows, load_drivers(), seed, Path(folder))
    return simulated_behaviour(tracks, windows, load_roundabout(site)) | safety


def miss(simulated: float, real: float, unit: str) -> float:
    return simulated - real if unit == "seconds" else simulated / real - 1


def judge(real: dict[str, float], runs: list[dict[str, float]], marks: dict) -> dict:
    """Compare the average of all runs with reality. Flow is judged at every entry."""
    checks = {}
    for name, mark in marks.items():
        keys = [k for k in real if k.startswith("flow_")] if name == "flow_per_entry" else [name]
        for key in keys:
            values = [r[key] for r in runs]
            difference = miss(float(np.mean(values)), real[key], mark["unit"])
            checks[key] = {
                "real": round(real[key], 3),
                "simulated": round(float(np.mean(values)), 3),
                "lowest_seed": round(min(values), 3),
                "highest_seed": round(max(values), 3),
                "miss": round(difference, 3),
                "limit": mark["limit"],
                "unit": mark["unit"],
                "passed": bool(abs(difference) <= mark["limit"]),
            }
    return checks


def report_only(real: float, values: list[float]) -> dict:
    """A measure without a pass mark. Some runs have too few waiting lorries to estimate a critical gap."""
    known = [v for v in values if not np.isnan(v)]
    return {
        "real": round(real, 3),
        "simulated": round(float(np.mean(known)), 3) if known else None,
        "runs_with_enough_data": len(known),
    }


def run() -> None:
    rule = rules()
    results = {}
    with ProcessPoolExecutor(WORKERS) as pool:
        for group, recordings in load_split().items():
            site = site_of(group)
            real = real_behaviour(site, recordings)
            runs = list(pool.map(one_run, [group] * len(rule["seeds"]), rule["seeds"]))
            others = {k: report_only(real[k], [r[k] for r in runs]) for k in rule["also_reported"]}
            results[group] = {
                "site": site,
                "used_for_calibration": group == "calibration",
                "vehicles": make_demand(site, recordings)[2],
                "checks": judge(real, runs, rule["pass_marks"]),
                "also_reported": others,
                "safety_per_run": {k: round(float(np.mean([r[k] for r in runs])), 1) for k in SAFETY},
            }
            passed = [c["passed"] for c in results[group]["checks"].values()]
            print(f"{group}: {sum(passed)} of {len(passed)} checks passed", flush=True)
            for name, c in results[group]["checks"].items():
                verdict = "pass" if c["passed"] else "FAIL"
                print(f"  {verdict} {name}: real {c['real']}, simulated {c['simulated']}")
    save("validation", results)
