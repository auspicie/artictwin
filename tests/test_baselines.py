import pytest

from artictwin.marl.baselines import fixed_action, run_fixed_policy
from artictwin.marl.config import load_config
from artictwin.marl.env import RingParallelEnv


def test_fixed_actions_are_different():
    assert fixed_action("slow", 8.0, 8.0) == 0
    assert fixed_action("maintain", 8.0, 8.0) == 1
    assert fixed_action("target", 7.0, 8.0) == 2
    assert fixed_action("target", 9.0, 8.0) == 1
    with pytest.raises(ValueError, match="unknown"):
        fixed_action("random", 8.0, 8.0)


@pytest.mark.parametrize("name", ["slow", "maintain", "target"])
def test_fixed_policy_completes_a_short_seed(name):
    env = RingParallelEnv(load_config())
    result = run_fixed_policy(env, name, seed=202701)
    assert result.steps_completed > 0
    assert result.collisions >= 0
    assert result.mean_speed_mps >= 0
    assert result.seed == 202701
    env.close()


def test_fixed_policy_result_is_reproducible():
    config = load_config()
    env1 = RingParallelEnv(config)
    env2 = RingParallelEnv(config)
    assert (
        run_fixed_policy(env1, "maintain", 1).as_dict()
        == run_fixed_policy(
            env2,
            "maintain",
            1,
        ).as_dict()
    )
