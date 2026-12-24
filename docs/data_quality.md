# openDD data quality report

**Purpose:** decide what openDD can and cannot support before using it to calibrate a roundabout simulation. Every number comes from the files in `results/`, which `uv run artictwin-data all` rebuilds. Definitions are in [measurements.md](measurements.md).

## In short

- The tracking is good enough to calibrate how drivers approach, give way and circulate.
- **openDD cannot validate how a trailer moves.** Its trailer records are copies of the towing vehicle.
- Results for cars are strong. Results for lorries with trailers are based on few drivers and are indicative only.

## The data

| | Calibration | Test | Transfer |
|---|---|---|---|
| Site | `rdb7` | `rdb7` | `rdb2` |
| Recordings | 40 | 17 | 56 |
| Hours | 5.35 | 2.37 | 7.48 |
| Vehicles per hour | 1,000 | 978 | 1,183 |
| Lorries with trailers | 171 | 80 | 290 |

The split was locked before anything was measured. Both sites are four-arm, single-lane roundabouts in Germany. `rdb2` also has a slip lane, whose traffic never enters the roundabout.

![Vehicle paths at both sites](figures/site_layouts.png)

## Finding 1: the trailer records are not trailers

openDD lists 332 trailers at `rdb7` and 367 at `rdb2`. Every one has exactly the same position and size as its towing vehicle in every frame, with only the heading mirrored. Used as they are, they would count lorries twice and suggest trailer angles that never happened.

The link between lorry and trailer is still useful. Most linked lorries (197 of 258 at `rdb7`, 255 of 302 at `rdb2`) have a recorded length under 8 m, typically about 3 m. That is the size of a cab, so the box appears to cover the cab and leave the trailer out.

![Recorded lorry lengths](figures/lorry_lengths.png)

**What was done:** the copies were removed, and the link was kept to identify lorries with trailers. Anything that depends on where a trailer ends is left out.

## Finding 2: the tracking is reliable

Speed calculated from position agrees with the recorded speed to about 0.03 m/s, and no track has missing frames. Clear faults were excluded: 70 of 7,753 vehicle tracks at `rdb7` (0.9%) and 67 of 8,934 at `rdb2` (0.75%), mostly because they last under two seconds. One duplicate track was also removed at `rdb2`.

The recorded heading of lorries with trailers is less accurate, typically 3 to 5 degrees off the direction of travel against about 2 degrees for cars.

## Finding 3: long vehicles behave differently

Lorries with trailers circulate at about 5.3 m/s, against 7.4 m/s for cars.

![Speeds by vehicle group](figures/speeds.png)

The critical gap is the shortest gap a driver would accept.

| Vehicles | Data | Critical gap | 95% interval | Drivers who rejected a gap |
|---|---|:-:|:-:|:-:|
| Cars and vans | Calibration | 3.9 s | 3.7 to 4.1 | 237 |
| Cars and vans | Test | 3.9 s | 3.6 to 4.1 | 109 |
| Cars and vans | Transfer | 3.9 s | 3.8 to 4.1 | 412 |
| All long vehicles | Transfer | 5.4 s | 5.0 to 5.9 | 39 |
| Lorries with trailers | Calibration | 5.3 s | 4.8 to 5.9 | 12, too few |
| Lorries with trailers | Transfer | 6.6 s | 5.4 to 7.6 | 21, too few |

Car drivers behave almost identically at both sites. Long vehicles need clearly longer gaps, but there are too few lorries with trailers to give a firm value for them alone.

![Accepted and rejected gaps](figures/gap_choices.png)

## What the data can support

| Use | Verdict |
|---|---|
| Traffic flows and routes | Yes |
| Car speeds, following distances and gap choices | Yes |
| Lorry speeds | Yes |
| Lorry gap choices | Indicative only |
| Lorry following distances | No. Only 5 to 13 cases in each data group |
| Trailer angle or swept path | **No** |

## Limits

- **German roads.** Traffic circulates anticlockwise. UK use needs a mirrored layout, and UK driver behaviour may differ.
- **Exiting vehicles.** Drivers may also wait for vehicles that turn out to leave before reaching them. These are not counted as conflicts.
- **Labels.** Some vehicles labelled "Bus" are linked to trailers, so they are probably lorries. They are grouped by trailer link and length instead of label.
- **Rule choices.** The exclusion limits were set after looking at typical values at both sites. They are far from normal driving, but they were not fixed in advance.

## Effect on the project

The articulated lorry model will be checked against known geometry, not this data. Validating it on real trailers needs measured trailer positions, for example from instrumented lorries.