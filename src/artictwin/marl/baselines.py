"""Fixed, seed-independent policies for Phase 5 comparisons."""

from dataclasses import dataclass

import numpy as np

from .env import RingParallelEnv


@dataclass(frozen=True)
class PolicyResult:
    seed: int
    policy: str
    steps_completed: int
    completed: bool
    collisions: int
    mean_speed_mps: float
    mean_gap_m: float
    mean_reward: float

    def as_dict(self) -> dict:
        return {
            "seed": self.seed,
            "policy": self.policy,
            "steps_completed": self.steps_completed,
            "completed": self.completed,
            "collisions": self.collisions,
            "mean_speed_mps": round(self.mean_speed_mps, 4),
            "mean_gap_m": round(self.mean_gap_m, 4),
            "mean_reward": round(self.mean_reward, 4),
        }


def fixed_action(name: str, speed: float, target_speed_mps: float) -> int:
    if name == "slow":
        return 0
    if name == "maintain":
        return 1
    if name == "target":
        return 2 if speed < target_speed_mps else 1
    raise ValueError(f"unknown fixed policy {name}")


def run_fixed_policy(
    env: RingParallelEnv,
    name: str,
    seed: int,
) -> PolicyResult:
    observations, _ = env.reset(seed=seed)
    speeds = []
    gaps = []
    rewards = {agent: 0.0 for agent in env.agents}
    collisions = 0
    step_completed = 0
    for step_index in range(env.config.episode_steps):
        step_completed = step_index + 1
        actions = {}
        for i, agent in enumerate(env.agents):
            speed = env.speeds[i]
            actions[agent] = fixed_action(name, speed, env.config.target_speed_mps)
            speeds.append(speed)
            gap, _ = env._forward_gap(i)
            gaps.append(gap)
        _, step_rewards, terminated, truncated, infos = env.step(actions)
        for agent in env.agents:
            rewards[agent] += step_rewards[agent]
            collisions += int(infos[agent]["collision"])
        if any(terminated.values()) or all(truncated.values()):
            observations, _ = env.reset(seed=seed)
            break
        observations = observations
    completed = step_completed == env.config.episode_steps and not any(terminated.values())
    return PolicyResult(
        seed=seed,
        policy=name,
        steps_completed=step_completed,
        completed=completed,
        collisions=collisions,
        mean_speed_mps=float(np.mean(speeds)) if speeds else 0.0,
        mean_gap_m=float(np.mean(gaps)) if gaps else 0.0,
        mean_reward=float(np.mean(list(rewards.values()))),
    )


def fixed_svo_action(
    forward_gap_m: float,
    speed_mps: float,
    target_speed_mps: float,
    svo_angle_deg: float,
) -> int:
    """Fixed SVO-inspired policy: close gaps make social agents slow down earlier."""
    if not 0 <= svo_angle_deg <= 90:
        raise ValueError("svo_angle_deg must be from zero to 90")
    threshold = 5.0 + (svo_angle_deg / 90.0) * 12.0
    if forward_gap_m < threshold:
        return 0
    if speed_mps < target_speed_mps:
        return 2
    return 1


def run_svo_policy(
    env: RingParallelEnv,
    svo_angle_deg: float,
    seed: int,
) -> PolicyResult:
    observations, _ = env.reset(seed=seed)
    speeds = []
    gaps = []
    rewards = {agent: 0.0 for agent in env.agents}
    collisions = 0
    step_completed = 0
    for step_index in range(env.config.episode_steps):
        step_completed = step_index + 1
        actions = {}
        for i, agent in enumerate(env.agents):
            speed = env.speeds[i]
            gap, _ = env._forward_gap(i)
            actions[agent] = fixed_svo_action(
                gap,
                speed,
                env.config.target_speed_mps,
                svo_angle_deg,
            )
            speeds.append(speed)
            gaps.append(gap)
        _, step_rewards, terminated, truncated, infos = env.step(actions)
        for agent in env.agents:
            rewards[agent] += step_rewards[agent]
            collisions += int(infos[agent]["collision"])
        if any(terminated.values()) or all(truncated.values()):
            break
    completed = step_completed == env.config.episode_steps and not any(terminated.values())
    return PolicyResult(
        seed=seed,
        policy=f"svo_{int(svo_angle_deg)}",
        steps_completed=step_completed,
        completed=completed,
        collisions=collisions,
        mean_speed_mps=float(np.mean(speeds)) if speeds else 0.0,
        mean_gap_m=float(np.mean(gaps)) if gaps else 0.0,
        mean_reward=float(np.mean(list(rewards.values()))),
    )
