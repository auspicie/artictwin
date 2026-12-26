"""Own and Social Value Orientation rewards."""

import math


def svo_reward(
    own_reward: float,
    peer_rewards: list[float],
    svo_angle_rad: float,
) -> float:
    """Mix an agent's own reward with the mean reward of its peers.

    Zero radians is selfish. ``pi/2`` is completely social.
    """
    if not math.isfinite(own_reward) or not all(math.isfinite(v) for v in peer_rewards):
        raise ValueError("rewards must be finite")
    if not -1e-9 <= svo_angle_rad <= math.pi / 2 + 1e-9:
        raise ValueError("svo_angle_rad must be between zero and pi/2")
    social = sum(peer_rewards) / len(peer_rewards) if peer_rewards else own_reward
    return math.cos(svo_angle_rad) * own_reward + math.sin(svo_angle_rad) * social
