"""Collect experiences and train a shared actor-critic policy."""

import json
from dataclasses import dataclass
from pathlib import Path

import matplotlib
import numpy as np
import torch

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from artictwin.data.paths import RESULTS

from .config import load_config
from .env import RingParallelEnv
from .policy import ActorCritic, compute_advantages, ppo_update


@dataclass
class RunSummary:
    steps: int
    episodes: int
    mean_reward: float
    mean_speed_mps: float
    collision_count: int
    completed_episode_count: int
    seed: int
    reward_history: list[float]
    speed_history: list[float]
    collision_history: list[int]

    def as_dict(self) -> dict:
        return {
            "steps": self.steps,
            "episodes": self.episodes,
            "mean_reward": round(self.mean_reward, 4),
            "mean_speed_mps": round(self.mean_speed_mps, 4),
            "collision_count": self.collision_count,
            "completed_episode_count": self.completed_episode_count,
            "seed": self.seed,
            "reward_history": [round(v, 4) for v in self.reward_history],
            "speed_history": [round(v, 4) for v in self.speed_history],
            "collision_history": self.collision_history,
        }


def collect(
    model: ActorCritic,
    env: RingParallelEnv,
    steps: int,
    seed: int,
) -> tuple[list[np.ndarray], RunSummary, list[dict]]:
    model.eval()
    rng = torch.Generator().manual_seed(seed)
    observations, _ = env.reset(seed=seed)
    experience: list[dict] = []
    episode_rewards: list[float] = []
    episode_reward = 0.0
    episode_speed = []
    episode_collisions = 0
    episode_count = 0
    completed_episode_count = 0
    collision_count = 0
    speeds = []
    reward_history = []
    speed_history = []
    collision_history = []

    for _ in range(steps):
        actions = {}
        log_probs = {}
        values = {}
        current_observations = {}
        for agent, observation in observations.items():
            action, log_prob, value = model.act(observation, rng)
            actions[agent] = action
            log_probs[agent] = log_prob
            values[agent] = value
            current_observations[agent] = observation

        next_observations, rewards, terminated, truncated, infos = env.step(actions)
        for agent in actions:
            done = bool(terminated[agent] or truncated[agent])
            experience.append(
                {
                    "observation": current_observations[agent],
                    "action": actions[agent],
                    "log_prob": log_probs[agent],
                    "value": values[agent],
                    "reward": float(rewards[agent]),
                    "done": done,
                }
            )
            episode_reward += float(rewards[agent])
            collision_count += int(infos[agent]["collision"])
            episode_collisions += int(infos[agent]["collision"])
            speeds.append(float(env.speeds[env.possible_agents.index(agent)]))
            episode_speed.append(float(env.speeds[env.possible_agents.index(agent)]))

        if any(terminated.values()) or all(truncated.values()):
            episode_count += 1
            episode_rewards.append(episode_reward)
            completed_episode_count += sum(truncated.values()) > 0
            reward_history.append(episode_reward)
            speed_history.append(float(np.mean(episode_speed)) if episode_speed else 0.0)
            collision_history.append(episode_collisions)
            episode_reward = 0.0
            episode_speed = []
            episode_collisions = 0
            observations, _ = env.reset(seed=seed + episode_count)
        else:
            observations = next_observations

    mean_reward = float(np.mean(episode_rewards)) if episode_rewards else episode_reward
    summary = RunSummary(
        steps=steps,
        episodes=episode_count,
        mean_reward=mean_reward,
        mean_speed_mps=float(np.mean(speeds)) if speeds else 0.0,
        collision_count=collision_count,
        completed_episode_count=completed_episode_count,
        seed=seed,
        reward_history=reward_history,
        speed_history=speed_history,
        collision_history=collision_history,
    )
    return [], summary, experience


def train(steps: int = 20000, seed: int | None = None) -> RunSummary:
    config = load_config()
    seed = config.seed if seed is None else seed
    torch.manual_seed(seed)
    np.random.seed(seed)
    env = RingParallelEnv(config)
    model = ActorCritic()
    _, summary, experience = collect(model, env, steps, seed)

    observations = np.stack([e["observation"] for e in experience])
    actions = np.array([e["action"] for e in experience])
    old_log_probs = np.array([e["log_prob"] for e in experience])
    rewards = np.array([e["reward"] for e in experience])
    values = np.array([e["value"] for e in experience])
    dones = np.array([e["done"] for e in experience])
    advantages, returns = compute_advantages(rewards, values, dones)
    model.train()
    losses = ppo_update(model, observations, actions, old_log_probs, advantages, returns)

    env.close()
    RESULTS.mkdir(parents=True, exist_ok=True)
    report = {
        "summary": summary.as_dict(),
        "losses": losses,
        "config": config.__dict__,
    }
    (RESULTS / "marl.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    write_figures(summary)
    return summary


def write_figures(summary: RunSummary) -> None:
    """Write reward, speed and collision histories into docs/figures."""
    figure = Path("docs") / "figures"
    figure.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.2), layout="constrained")
    axes[0].plot(summary.reward_history, color="#C8323C")
    axes[0].set(title="Reward by episode", xlabel="Episode", ylabel="Total reward")
    axes[1].plot(summary.speed_history, color="#4C9BE8")
    axes[1].set(title="Mean speed", xlabel="Episode", ylabel="m/s")
    axes[2].plot(summary.collision_history, color="#F2A541")
    axes[2].set(title="Collisions", xlabel="Episode", ylabel="Collisions")
    fig.savefig(figure / "marl_training.png", dpi=120, bbox_inches="tight")
    plt.close(fig)
