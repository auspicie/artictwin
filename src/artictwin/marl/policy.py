"""Shared actor-critic policy and PPO update."""

import numpy as np
import torch
from torch import nn

from .env import OBSERVATION_SIZE


class ActorCritic(nn.Module):
    def __init__(self, observation_size: int = OBSERVATION_SIZE, action_count: int = 3):
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(observation_size, 64),
            nn.Tanh(),
            nn.Linear(64, 64),
            nn.Tanh(),
        )
        self.actor = nn.Linear(64, action_count)
        self.critic = nn.Linear(64, 1)

    def forward(self, observation: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        hidden = self.shared(observation)
        return self.actor(hidden), self.critic(hidden).squeeze(-1)

    def act(self, observation: np.ndarray, rng: torch.Generator) -> tuple[int, float, float]:
        tensor = torch.as_tensor(observation, dtype=torch.float32).unsqueeze(0)
        logits, value = self(tensor)
        probabilities = torch.distributions.Categorical(logits=logits)
        action = probabilities.sample()
        return int(action.item()), float(probabilities.log_prob(action).item()), float(value.item())


def compute_advantages(
    rewards: np.ndarray,
    values: np.ndarray,
    dones: np.ndarray,
    gamma: float = 0.99,
    lambda_: float = 0.95,
) -> tuple[np.ndarray, np.ndarray]:
    """Generalized advantage estimation for one batched rollout."""
    if rewards.shape != values.shape or rewards.shape != dones.shape:
        raise ValueError("rewards, values and dones must have the same shape")
    advantages = np.zeros_like(rewards)
    gae = 0.0
    for i in range(len(rewards) - 1, -1, -1):
        next_value = values[i + 1] if i + 1 < len(values) else 0.0
        next_done = dones[i]
        delta = rewards[i] + gamma * next_value * (1 - next_done) - values[i]
        gae = delta + gamma * lambda_ * (1 - next_done) * gae
        advantages[i] = gae
    returns = advantages + values
    return advantages, returns


def ppo_update(
    model: ActorCritic,
    observations: np.ndarray,
    actions: np.ndarray,
    old_log_probs: np.ndarray,
    advantages: np.ndarray,
    returns: np.ndarray,
    epochs: int = 3,
    minibatch_size: int = 128,
    learning_rate: float = 3e-4,
) -> dict[str, float]:
    """Small PPO update over a shared-agent batch."""
    if len(observations) == 0:
        return {"policy_loss": 0.0, "value_loss": 0.0, "entropy": 0.0}
    observations_t = torch.as_tensor(observations, dtype=torch.float32)
    actions_t = torch.as_tensor(actions, dtype=torch.long)
    old_log_probs_t = torch.as_tensor(old_log_probs, dtype=torch.float32)
    advantages_t = torch.as_tensor(advantages, dtype=torch.float32)
    advantages_t = (advantages_t - advantages_t.mean()) / (advantages_t.std(unbiased=False) + 1e-8)
    returns_t = torch.as_tensor(returns, dtype=torch.float32)

    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    policy_loss = value_loss = entropy_value = 0.0
    steps = 0
    permutation = np.arange(len(observations))
    for _ in range(epochs):
        np.random.shuffle(permutation)
        for start in range(0, len(permutation), minibatch_size):
            index = permutation[start : start + minibatch_size]
            logits, values = model(observations_t[index])
            distribution = torch.distributions.Categorical(logits=logits)
            new_log_probs = distribution.log_prob(actions_t[index])
            ratio = torch.exp(new_log_probs - old_log_probs_t[index])
            clipped = torch.clamp(ratio, 0.8, 1.2)
            policy = -torch.min(
                ratio * advantages_t[index],
                clipped * advantages_t[index],
            ).mean()
            value = ((values - returns_t[index]) ** 2).mean()
            entropy = distribution.entropy().mean()
            loss = policy + 0.5 * value - 0.01 * entropy
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 0.5)
            optimizer.step()
            policy_loss += float(policy.item())
            value_loss += float(value.item())
            entropy_value += float(entropy.item())
            steps += 1
    return {
        "policy_loss": policy_loss / max(1, steps),
        "value_loss": value_loss / max(1, steps),
        "entropy": entropy_value / max(1, steps),
    }
