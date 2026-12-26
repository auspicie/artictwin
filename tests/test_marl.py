import math

import numpy as np
import pytest
import torch

from artictwin.marl import RingParallelEnv, load_config, svo_reward
from artictwin.marl.policy import ActorCritic, compute_advantages, ppo_update


def test_ring_config_is_loaded_and_has_four_agents():
    env = RingParallelEnv(load_config())
    assert env.possible_agents == ["lorry_0", "lorry_1", "lorry_2", "lorry_3"]
    env.close()


def test_reset_and_step_have_fixed_shapes():
    env = RingParallelEnv(load_config())
    observations, _ = env.reset(seed=3)
    assert set(observations) == set(env.possible_agents)
    assert all(observation.shape == (13,) for observation in observations.values())
    assert all(-1 <= observation.min() and observation.max() <= 1 for observation in observations.values())

    actions = {agent: 1 for agent in env.agents}
    observations, rewards, terminated, truncated, infos = env.step(actions)
    assert set(observations) == set(env.possible_agents)
    assert set(rewards) == set(env.possible_agents)
    assert set(terminated) == set(env.possible_agents)
    assert set(truncated) == set(env.possible_agents)
    assert set(infos) == set(env.possible_agents)
    env.close()


def test_invalid_action_is_rejected():
    env = RingParallelEnv(load_config())
    env.reset(seed=1)
    with pytest.raises(ValueError, match="invalid action"):
        env.step({agent: 9 for agent in env.agents})


def test_missing_agent_action_is_rejected():
    env = RingParallelEnv(load_config())
    env.reset(seed=1)
    with pytest.raises(ValueError, match="every live agent"):
        env.step({})


def test_svo_extremes_are_expected():
    assert svo_reward(2.0, [0.0], 0.0) == pytest.approx(2.0)
    assert svo_reward(2.0, [0.0], math.pi / 2) == pytest.approx(0.0)

    # The average is used when more than one peer is present.
    assert svo_reward(2.0, [2.0, 0.0], math.pi / 4) == pytest.approx(
        math.cos(math.pi / 4) * 2.0 + math.sin(math.pi / 4),
    )


def test_svo_rejects_bad_angles_and_rewards():
    with pytest.raises(ValueError, match="svo_angle"):
        svo_reward(1.0, [1.0], -0.1)
    with pytest.raises(ValueError, match="finite"):
        svo_reward(float("nan"), [1.0], 0.0)


def test_actor_critic_output_shapes_and_action_range():
    torch.manual_seed(3)
    model = ActorCritic()
    observation = np.zeros(13, dtype=np.float32)
    logits, value = model(torch.as_tensor(observation).unsqueeze(0))
    assert logits.shape == (1, 3)
    assert value.shape == (1,)
    action, log_prob, value_single = model.act(observation, torch.Generator().manual_seed(3))
    assert action in (0, 1, 2)
    assert np.isfinite(log_prob)
    assert np.isfinite(value_single)


def test_gae_returns_and_advantages():
    rewards = np.array([1.0, 1.0, 1.0])
    values = np.array([1.0, 1.0, 1.0])
    dones = np.array([0.0, 0.0, 1.0])
    advantages, returns = compute_advantages(rewards, values, dones)
    assert advantages.shape == rewards.shape
    assert returns.shape == rewards.shape
    assert np.isfinite(advantages).all()
    assert np.isfinite(returns).all()


def test_bad_gae_shapes_are_rejected():
    with pytest.raises(ValueError, match="same shape"):
        compute_advantages(np.zeros(3), np.zeros(2), np.zeros(3))


def test_one_small_ppo_update_runs():
    torch.manual_seed(1)
    model = ActorCritic()
    observations = np.zeros((12, 13), dtype=np.float32)
    actions = np.array([0, 1, 2] * 4)
    old_log_probs = np.zeros(12)
    advantages = np.zeros(12)
    returns = np.ones(12)
    result = ppo_update(
        model,
        observations,
        actions,
        old_log_probs,
        advantages,
        returns,
        epochs=1,
        minibatch_size=4,
    )
    assert set(result) == {"policy_loss", "value_loss", "entropy"}
    assert all(np.isfinite(v) for v in result.values())


def test_short_collection_and_training_report(tmp_path, monkeypatch):
    from artictwin.data.paths import RESULTS
    from artictwin.marl.train import train

    original = RESULTS
    monkeypatch.setattr("artictwin.marl.train.RESULTS", tmp_path)
    monkeypatch.setattr("artictwin.marl.train.write_figures", lambda summary: None)
    summary = train(steps=200, seed=5)

    assert summary.steps == 200
    assert summary.seed == 5
    assert summary.mean_speed_mps >= 0
    assert (tmp_path / "marl.json").exists()

    monkeypatch.setattr("artictwin.marl.train.RESULTS", original)
