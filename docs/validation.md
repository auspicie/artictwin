# Validating the simulation

**Question:** do the simulated drivers behave enough like real ones to be used for studying autonomous lorries?

## In short

- **Every pass mark was met**, on unseen recordings and at a second roundabout without retuning. The pass marks were fixed before the first simulation.
- **At the first roundabout the match is close**, within 5% on every pass mark, and 0.01 s on the critical gap of cars.
- **At the second it is noticeably weaker.** Cars approach 12% too fast and enter 12% too quickly. That is inside the limit, but not by much.
- **The simulation says nothing about crashes.** SUMO's drivers are built to avoid them.

Every number here is in `results/validation.json` unless stated otherwise. To rebuild it, run `uv run artictwin-sim validate`.

## Rules, set before the first simulation

These rules were committed on 25 December 2026, before any simulation was run. The exact limits are in [`configs/validation.yaml`](../configs/validation.yaml).

| Check | Pass mark | What it tests |
|---|---|---|
| Vehicles entering per hour, at each entry | Within 15% | Weak. The real arrivals are fed in, so this only shows that traffic is not getting stuck |
| Mean speed 10 m before the give-way line | Within 15% | How drivers approach |
| Mean speed while circulating | Within 15% | How drivers handle the curve |
| Critical gap of cars and vans | Within 0.5 s | How drivers decide to enter |
| Mean entry time of cars and vans | Within 15% | Everything together: approaching, waiting and entering |

- **Entry time** runs from 10 m before the give-way line until the vehicle's front reaches the conflict line.
- Speeds are checked separately for cars and vans and for long vehicles.
- Each result is the average over 10 random seeds.
- **Calibration** uses only the 40 calibration recordings. The settings are then locked.
- **Testing** uses the 17 held-back recordings, then the second roundabout without any recalibration.
- Every pass mark is reported, including failures.

### Two changes from the project plan

Both were made before any simulation was run.

1. **Critical gap instead of the median accepted gap.** The plan asked for the median accepted gap to match within 0.5 s. In the real calibration data that median is 20.8 s, with a 95% interval of 18.8 to 23.1 s, so the target is smaller than the uncertainty in the data. It also mostly reflects how busy the road is. The critical gap describes the driver's decision and is known to about 0.2 s. The original measure is still reported.
2. **Entry time was added.** It is the hardest check, and delay is what later phases need to predict.

## Method

1. **Network:** each roundabout is built from the openDD lane map. The simulated stop lines fall within about 1.5 m of the real give-way line.
2. **Traffic:** every real vehicle is replayed. It appears where and when the drone first saw it, and takes its real entry and exit. The simulation decides everything else.
3. **Measurement:** simulated vehicles go through the same code as the real ones.
4. **Calibration:** four driver settings were read from the data. Ten more were found by trying 168 combinations on the calibration recordings only. The result is in [`configs/drivers.yaml`](../configs/drivers.yaml).

The most important setting was how assertive drivers are, meaning how willing they are to make circulating traffic ease off. Without it, simulated drivers waited for much longer gaps than real ones.

## Results

![Each check as a share of its limit](figures/validation_checks.png)

The grey band is the pass range.

| Check | Test: real | Test: simulated | Transfer: real | Transfer: simulated |
|---|:-:|:-:|:-:|:-:|
| Approach speed, cars (m/s) | 7.44 | 7.45 | 6.83 | 7.67 |
| Approach speed, long vehicles (m/s) | 6.62 | 6.35 | 6.21 | 6.42 |
| Circulating speed, cars (m/s) | 7.51 | 7.64 | 7.35 | 7.69 |
| Circulating speed, long vehicles (m/s) | 5.56 | 5.83 | 5.58 | 5.91 |
| Critical gap, cars (s) | 3.87 | 3.86 | 3.93 | 3.86 |
| Mean entry time, cars (s) | 3.23 | 3.22 | 3.42 | 3.00 |

Vehicles entering per hour matched within 1% everywhere, as expected when real arrivals are fed in.

![Spread of entry times](figures/entry_times.png)

At the first roundabout the whole spread of entry times matches, not just the average. At the second, too many simulated cars enter without slowing much.

## What the simulation can be used for

| Use | Verdict |
|---|---|
| How cars choose gaps | Yes, at both sites |
| Speeds and delays at the first roundabout | Yes |
| Delays at a different roundabout | With care. Expect errors of about 12%, or recalibrate |
| Comparing one lorry policy with another in the same traffic | Yes, this is what later phases need |
| How lorry drivers choose gaps | Indicative only. Few real lorries had to wait |
| Predicting how often crashes happen | **No** |

## Known weaknesses

- **Stopping.** About 10% of simulated cars stop at the line, against 5 to 7% of real ones. Real drivers more often keep creeping forward.
- **The second roundabout.** Drivers there approach more slowly, probably because of its layout. The simulation applies the first roundabout's approach speed everywhere.
- **Crashes.** There were none in any run, but SUMO's drivers are designed that way. It is not evidence of safety. Later phases need near-miss measures instead.
- **Trailers.** SUMO moves a lorry along the lane as a bendy line, so its trailer never cuts the corner. Phase 3 adds that.
- **Lorry length.** openDD does not record it, so lorries with trailers are given 16.5 m.
- **Known routes.** SUMO's drivers know which circulating vehicles are about to leave. Real drivers have to guess.
- **Left out.** Vehicles already inside when a recording started were not simulated, about 1 to 2% of traffic. Neither was the slip lane at the second site.
- **Both sites are German and single-lane.** Nothing here has been tested on UK traffic.
