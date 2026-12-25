# Validating the simulation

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
