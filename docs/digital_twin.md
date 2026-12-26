# Replayed digital twin prototype

**This is a replayed visualisation, not a live Felixstowe digital twin.**

It reads a historical openDD recording and places the recorded vehicle points on
the matching map. It does not receive live sensor data and does not claim live
collision or TTC knowledge.

## Start

```shell
uv run artictwin-twin run
```

Then open the local Streamlit address. Use **Play replay**, **Pause**, **Reset**
and the playback-speed slider.

## What it shows

- vehicle points at the nearest historical timestamp
- replay timestamp
- vehicle count
- mean speed
- mean gap in the nearest x-axis snapshot
- replay-to-wall-clock timestamp error

## What it does not show

- live Felixstowe traffic
- live TTC or collision prediction
- articulated-trailer position
- a live company operational system

## Latency

The replay clock maps one replay second to wall-clock seconds using the playback
rate. The UI measures frame lookup and chart render time. It does not claim a
live network latency.

The 100-sample probe recorded:

| Measure | Mean | 95th percentile |
|---|:-:|:-:|
| Replay timestamp error | 29.70 ms | 16.68 ms |
| Frame load | 17.29 ms | - |
| Render | 19.45 ms | 33.64 ms |

The replay timestamp mean passed the configured 100 ms target.
