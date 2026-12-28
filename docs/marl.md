# Shared-policy multi-agent reinforcement learning

**Status:** 2,000-step proof-of-life run. This is not a trained control system.

## Purpose

Phase 4 adds a small PettingZoo environment and one PyTorch actor-critic
policy shared by every lorry. The policy is trained with a short PPO update.

It is deliberately not a roundabout twin. Its ring has no junction geometry,
no real lorry dynamics and no calibrated human-traffic replay.

## Environment

- 120 m circular ring
- Two to four lorries
- 300 steps per episode
- 0.5 s per step
- Three actions: slow, maintain and accelerate
- Observations contain ring position, speed, trailer lag, nearest gaps,
  nearby speeds, episode progress and the Social Value Orientation angle

## Reward

Each agent receives a mixture of its own reward and the mean peer reward:

```text
reward = cos(svo) * own_reward + sin(svo) * mean_peer_reward
```

The own reward rewards progress and target speed. It penalises large lag,
too little gap and following too far behind.

- SVO angle 0 degrees: selfish
- SVO angle 45 degrees: mixed
- SVO angle 90 degrees: social

## Results of the first run

The `seed=20261226` run collected 2,000 environment steps.

| Result                                    |  Value  |
| ----------------------------------------- | :------: |
| Episodes                                  |    61    |
| Completed episodes                        |    0    |
| Mean speed                                | 5.58 m/s |
| Collision count                           |    63    |
| Environment step collisions per 100 steps |   3.15   |
| Mean reward                               |  55.33  |

The run passes the speed and collision pass marks, but fails the episode
completion pass mark:

| Pass mark          |           Target           |   Run   | Result |
| ------------------ | :-------------------------: | :------: | ------ |
| Episodes completed |        at least 80%        |    0%    | Fail   |
| Step collisions    | fewer than 10 per 100 steps |   3.15   | Pass   |
| Mean speed         |       at least 4 m/s       | 5.58 m/s | Pass   |

This is a negative but useful result: a policy can produce steady speed and
few collisions without completing an episode in the current environment.

![Phase 4 training history](figures/marl_training.png)

## Limitations

- The ring is not a roundabout
- There is no SUMO integration in this environment
- The trailer lag is a toy state, not the Phase 3 geometry
- The collisions are simple distance checks
- No near-miss, TTC or post-encroachment model is used yet
- PPO has not been shown to outperform a fixed policy

## Reproduce

```shell
uv run artictwin-marl train --steps 2000 --seed 20261226
```

The report is written to `results/marl.json` and the plot to
`docs/figures/marl_training.png`.
