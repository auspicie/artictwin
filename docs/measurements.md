# What is measured, and how

These definitions were written before the gap results were calculated. Two were then corrected, as noted at the end. Results are in `results/traffic.json` and `results/gaps.json`.

## Data groups

| Group | Recordings | Use |
|---|---|---|
| `calibration` | 40 from `rdb7` | The only group used to make modelling choices |
| `test` | 17 from `rdb7` | Held back to test the calibrated model |
| `transfer` | 56 from `rdb2` | Tests the model on a second roundabout without recalibration |

## Vehicle groups

| Group | Meaning |
|---|---|
| `light` | Cars and vans |
| `large_rigid` | Lorries and buses without a trailer, and anything 8 m or longer |
| `lorry_with_trailer` | Lorries and buses that openDD links to a trailer |

openDD does not record where trailers are, and the box of a towing lorry often covers only the cab. Anything that depends on the rear of these lorries is therefore left out.

## Reference lines

- **Give-way line:** a circle fitted to the give-way markings in the openDD map (about 20 m radius).
- **Conflict line:** where an entry lane joins the circulating lane.
- **Upstream line:** 10 m before the give-way line. It was first set at 20 m, but about a third of lorries were not yet in view there.

## Traffic

- **Flow:** vehicles whose front crosses the give-way line, per hour of recording. Slip lane traffic is counted separately because it never enters the roundabout.
- **Routes:** share of each entry's vehicles that leave by each exit, from complete tracks only.
- **Speeds:** at the upstream line, at the give-way line, and the median while circulating.
- **Time headway:** time between the fronts of two successive vehicles at the upstream line. Only headways under 6 s are kept, because longer ones are not following.
- **Net time gap:** time from the rear of the leader to the front of the follower at the same line.
- **Queue spacing:** distance from the rear of a stationary vehicle to the front of the stationary vehicle behind it.

## Gaps

- **Gap:** time between the fronts of two successive circulating vehicles at the conflict line of an entry.
- **At the line:** a driver starts judging gaps once the front of the vehicle is within 5 m of the give-way line and the vehicle ahead has entered.
- **Rejected gap:** a whole gap that passes while the driver is at the line.
- **Accepted gap:** the gap in which the vehicle's own front reaches the conflict line.
- **First vehicle only:** if several vehicles enter in one gap, only the first counts as accepting it. The time between them is the **follow-up time**, provided the second was already within 10 m of the give-way line when the first entered.
- **Left out:** gaps that start behind a lorry with a trailer, because the trailer fills an unknown part of the gap.
- **Critical gap:** the shortest gap a driver would accept. It cannot be observed directly, only bracketed between the longest rejected gap and the accepted gap. It is estimated by maximum likelihood with a log-normal distribution. Drivers who rejected nothing are included, with no lower limit.
- **Uncertainty:** 95% intervals from resampling whole recordings, because vehicles in one recording are not independent.
- **Minimum sample:** an estimate from fewer than 30 drivers who rejected a gap is reported as not reliable.

## Corrections after the first run

1. **Critical gap:** the first version used only drivers who had rejected a gap. A test on simulated drivers with a known critical gap showed that this overestimates it, by 0.6 to 1.2 s when drivers arrive at random moments, because cautious drivers reject more often. All first-in-gap drivers are now used, which recovers the true value to within 0.2 s.
2. **Follow-up time:** the first version required the second vehicle to be within 5 m of the line while the first was entering, which is impossible because the first vehicle is in the way. The limit is now 10 m.
