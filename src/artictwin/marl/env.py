"""PettingZoo parallel ring environment for two to four autonomous lorries."""

import math

import gymnasium as gym
import numpy as np
from pettingzoo.utils.env import ActionDict, ObsDict, ParallelEnv

from .config import RingConfig
from .reward import svo_reward

OBSERVATION_SIZE = 13


class RingParallelEnv(ParallelEnv):
    """A small circular lane where every agent controls its longitudinal speed.

    This is an environment for policy development, not a calibrated roundabout twin.
    The lorry's trailer lag is an inexpensive internal state, not openDD validation.
    """

    metadata = {"render_modes": ["human"], "name": "artictwin_ring_v0"}

    def __init__(self, config: RingConfig, render_mode: str | None = None):
        super().__init__()
        self.config = config
        self.possible_agents = [f"lorry_{i}" for i in range(config.agent_count)]
        self.agents = list(self.possible_agents)
        self.render_mode = render_mode
        self.rng = np.random.default_rng(config.seed)
        self.positions = np.zeros(config.agent_count)
        self.speeds = np.zeros(config.agent_count)
        self.trailer_lags = np.zeros(config.agent_count)
        self.previous_positions = np.zeros(config.agent_count)
        self.step_count = 0
        self.svo_cos = math.cos(math.radians(config.svo_angle_deg))
        self.svo_sin = math.sin(math.radians(config.svo_angle_deg))
        self.observation_space = gym.spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(OBSERVATION_SIZE,),
            dtype=np.float32,
        )
        self.action_space = gym.spaces.Discrete(3)

    def reset(self, seed: int | None = None, options: dict | None = None) -> tuple[ObsDict, dict]:
        del options
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self.agents = list(self.possible_agents)
        self.step_count = 0
        for i in range(self.config.agent_count):
            self.positions[i] = i * self.config.ring_length_m / self.config.agent_count
            self.speeds[i] = 0.6 * self.config.target_speed_mps
            self.trailer_lags[i] = 0.0
        self.previous_positions = self.positions.copy()
        return self._observations(), {agent: {} for agent in self.agents}

    def _forward_gap(self, index: int) -> tuple[float, float]:
        own = self.positions[index]
        ahead = []
        for j, position in enumerate(self.positions):
            if j == index:
                continue
            gap = (position - own) % self.config.ring_length_m
            ahead.append((gap, self.speeds[j]))
        if not ahead:
            return self.config.ring_length_m, 0.0
        gap, other_speed = min(ahead, key=lambda value: value[0])
        return gap, other_speed

    def _behind_gap(self, index: int) -> tuple[float, float]:
        own = self.positions[index]
        behind = [
            ((own - position) % self.config.ring_length_m, self.speeds[j])
            for j, position in enumerate(self.positions)
            if j != index
        ]
        gap, other_speed = min(behind, key=lambda value: value[0])
        return gap, other_speed

    def _observe(self, index: int) -> np.ndarray:
        position = self.positions[index]
        angle = 2 * math.pi * position / self.config.ring_length_m
        speed = self.speeds[index]
        lag = self.trailer_lags[index]
        forward_gap, forward_speed = self._forward_gap(index)
        behind_gap, behind_speed = self._behind_gap(index)
        target = self.config.target_speed_mps
        svo_angle = math.radians(self.config.svo_angle_deg)
        return np.clip(
            np.array(
                [
                    math.sin(angle),
                    math.cos(angle),
                    speed / self.config.speed_limit_mps,
                    lag / 0.5,
                    forward_gap / self.config.ring_length_m,
                    forward_speed / self.config.speed_limit_mps,
                    behind_gap / self.config.ring_length_m,
                    behind_speed / self.config.speed_limit_mps,
                    (speed - target) / target,
                    float(index) / max(1, self.config.agent_count - 1),
                    self.step_count / self.config.episode_steps,
                    math.cos(svo_angle),
                    math.sin(svo_angle),
                ],
                dtype=np.float32,
            ),
            -1.0,
            1.0,
        )

    def _observations(self) -> ObsDict:
        return {agent: self._observe(i) for i, agent in enumerate(self.agents)}

    def _own_rewards(self) -> dict[str, float]:
        own = {}
        for agent in self.agents:
            progress = (self.positions[i] - self.previous_positions[i]) % self.config.ring_length_m
            forward_gap, forward_speed = self._forward_gap(i)
            behind_gap, behind_speed = self._behind_gap(i)
            speed_error = abs(self.speeds[i] - self.config.target_speed_mps)
            own[agent] = (
                0.15 * progress
                - 0.03 * speed_error
                - 0.05 * abs(self.trailer_lags[i])
                - 0.02 * max(0, self.config.minimum_gap_m - forward_gap)
                - 0.002 * max(0, behind_gap - 2 * self.config.minimum_gap_m)
                + 0.002 * max(0, forward_speed - behind_speed)
            )
        return own

    def step(self, actions: ActionDict) -> tuple[ObsDict, dict, dict, dict, dict]:
        if set(actions) != set(self.agents):
            raise ValueError("every live agent must provide an action")

        own_before = self._own_rewards()
        self.previous_positions = self.positions.copy()
        for i, agent in enumerate(self.agents):
            action = int(actions[agent])
            if action not in (0, 1, 2):
                raise ValueError(f"invalid action {action}")
            change = (-1.0, 0.0, 1.0)[action]
            self.speeds[i] = float(
                np.clip(
                    self.speeds[i] + change * self.config.step_s,
                    0.0,
                    self.config.speed_limit_mps,
                )
            )
            self.trailer_lags[i] = float(
                np.clip(
                    0.75 * self.trailer_lags[i]
                    + 0.03 * math.sin(2 * math.pi * self.positions[i] / self.config.ring_length_m),
                    -0.5,
                    0.5,
                )
            )
            self.positions[i] = (
                self.positions[i] + self.speeds[i] * self.config.step_s
            ) % self.config.ring_length_m

        self.step_count += 1
        own_after = self._own_rewards()
        combined = {}
        for i, agent in enumerate(self.agents):
            own = own_after[agent]
            peers = [own_after[peer] for peer in self.agents if peer != agent]
            combined[agent] = svo_reward(own, peers, math.radians(self.config.svo_angle_deg))

        collisions = {}
        for i, agent in enumerate(self.agents):
            forward_gap, _ = self._forward_gap(i)
            collisions[agent] = forward_gap < self.config.minimum_gap_m / 2

        terminated = {agent: collisions[agent] for agent in self.agents}
        truncated = {agent: self.step_count >= self.config.episode_steps for agent in self.agents}
        rewards = combined
        infos = {
            agent: {
                "own_reward_before": float(own_before[agent]),
                "own_reward": float(own_after[agent]),
                "collision": collisions[agent],
            }
            for agent in self.agents
        }
        return self._observations(), rewards, terminated, truncated, infos

    def render(self) -> None:
        if self.render_mode == "human":
            print(
                "step",
                self.step_count,
                "positions",
                np.round(self.positions, 1).tolist(),
                "speeds",
                np.round(self.speeds, 1).tolist(),
            )

    def close(self) -> None:
        return None
