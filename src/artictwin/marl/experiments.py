"""Five-seed experiment runner for Phase 5."""

import json
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from artictwin.data.paths import RESULTS

from .baselines import run_fixed_policy, run_svo_policy
from .config import load_config
from .env import RingParallelEnv


@dataclass(frozen=True)
class SeedResult:
    seed: int
    policy: str
    mean_reward: float
    mean_speed_mps: float
    collisions: int
    completed: bool


def bootstrap_confidence_interval(values: list[float], seed: int = 202705) -> tuple[float, float]:
    """Bias-aware bootstrap interval for only five or more seed means."""
    array = np.asarray(values, dtype=float)
    if array.size == 0:
        raise ValueError("values must not be empty")
    if not np.isfinite(array).all():
        raise ValueError("values must be finite")
    rng = np.random.default_rng(seed)
    means = rng.choice(array, size=(5000, array.size), replace=True).mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def paired_difference_interval(
    baseline: list[float],
    candidate: list[float],
    seed: int = 202705,
) -> tuple[float, float]:
    """Bootstrap candidate-minus-baseline difference across paired seeds."""
    if len(baseline) != len(candidate):
        raise ValueError("paired values must have the same length")
    baseline_array = np.asarray(baseline, dtype=float)
    candidate_array = np.asarray(candidate, dtype=float)
    rng = np.random.default_rng(seed)
    paired = candidate_array - baseline_array
    differences = rng.choice(paired, size=(5000, len(paired)), replace=True).mean(axis=1)
    low, high = np.percentile(differences, [2.5, 97.5])
    return float(low), float(high)


def run_experiment() -> dict:
    config = load_config()
    seeds = [202701, 202702, 202703, 202704, 202705]
    policies = ("slow", "maintain", "target", "svo_0", "svo_45", "svo_90")
    rows = []
    for policy in policies:
        for seed in seeds:
            env = RingParallelEnv(config)
            result = (
                run_fixed_policy(env, policy, seed)
                if policy in ("slow", "maintain", "target")
                else run_svo_policy(env, int(policy.split("_")[1]), seed)
            )
            env.close()
            rows.append(
                SeedResult(
                    seed=seed,
                    policy=policy,
                    mean_reward=result.mean_reward,
                    mean_speed_mps=result.mean_speed_mps,
                    collisions=result.collisions,
                    completed=result.completed,
                ),
            )

    summary = {}
    for policy in policies:
        subset = [row for row in rows if row.policy == policy]
        rewards = [row.mean_reward for row in subset]
        speeds = [row.mean_speed_mps for row in subset]
        collisions = [row.collisions for row in subset]
        reward_interval = bootstrap_confidence_interval(rewards)
        speed_interval = bootstrap_confidence_interval(speeds)
        summary[policy] = {
            "reward_mean": round(float(np.mean(rewards)), 4),
            "reward_95": [round(reward_interval[0], 4), round(reward_interval[1], 4)],
            "speed_mean": round(float(np.mean(speeds)), 4),
            "speed_95": [round(speed_interval[0], 4), round(speed_interval[1], 4)],
            "collision_mean": round(float(np.mean(collisions)), 4),
            "completed_fraction": round(float(np.mean([row.completed for row in subset])), 4),
        }
    report = {"seeds": seeds, "policies": summary, "rows": [row.__dict__ for row in rows]}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "experiments.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    write_experiment_figure(report)
    return report


def write_experiment_figure(report: dict) -> None:
    """Plot mean reward, speed and completion fraction for every fixed policy."""
    policies = list(report["policies"])
    x = np.arange(len(policies))
    reward = [report["policies"][name]["reward_mean"] for name in policies]
    speed = [report["policies"][name]["speed_mean"] for name in policies]
    completed = [report["policies"][name]["completed_fraction"] for name in policies]

    figure, axes = plt.subplots(1, 3, figsize=(12, 3.5), layout="constrained")
    axes[0].bar(x, reward, color="#C8323C")
    axes[0].set(title="Mean reward", xticks=x, xticklabels=policies, ylabel="Reward")
    axes[1].bar(x, speed, color="#4C9BE8")
    axes[1].set(title="Mean speed", xticks=x, xticklabels=policies, ylabel="m/s")
    axes[2].bar(x, completed, color="#3A9D5D")
    axes[2].set(title="Completed fraction", xticks=x, xticklabels=policies, ylabel="Share")

    output = RESULTS.parent / "docs" / "figures" / "experiments.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=120, bbox_inches="tight")
