# Phase 5 policy experiments

**Question:** does a Social Value Orientation policy improve reward or speed
against fixed, simple policies?

## Method

The experiment runs six policies on each of five locked seeds:

- `slow`: always slow
- `maintain`: always maintain
- `target`: accelerate below target speed, otherwise maintain
- `svo_0`: fixed rule with a selfish threshold
- `svo_45`: fixed rule with a mixed threshold
- `svo_90`: fixed rule with a social threshold

The last three are fixed policy approximations, not trained PPO policies.

The 95 percent intervals are seed bootstrap intervals. They describe the
uncertainty of the sampled seed means, not a guarantee for new environments.

## Results

The first run produced the following mean values:

| Policy | Mean reward | Mean speed (m/s) | Mean collisions | Completed |
|---|:-:|:-:|:-:|:-:|
| Slow | -117.44 | 0.09 | 0 | 100% |
| Maintain | 93.56 | 4.80 | 0 | 100% |
| Target | 240.62 | 8.25 | 0 | 100% |
| SVO 0 | 240.62 | 8.25 | 0 | 100% |
| SVO 45 | 240.62 | 8.25 | 0 | 100% |
| SVO 90 | 240.62 | 8.25 | 0 | 100% |

The bootstrap intervals for all fixed policies collapsed to zero because the
environment produced exactly the same result for every seed. This is evidence
of no seed variation in these fixed policies, not evidence of a universal
policy result.

The SVO angles did not produce a different policy in this run because the
forward gaps remained above every threshold.

## Safety and efficiency

- TTC is available, but no real lorry collision data is available
- The fixed policies have no collision events in this ideal ring
- This does not demonstrate safe lorry operation
- Delay and queue spread are not yet compared in the experiment

## Conclusion

The target policy is the best fixed policy on this environment. The SVO
approximations match the target policy, not the PPO policy. The result is useful
for a baseline, but it does not answer whether learned socially aware PPO is
better than a fixed policy.
