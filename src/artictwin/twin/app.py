"""Streamlit replay dashboard. It uses historical openDD data only."""

import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from artictwin.twin.dashboard import snapshot
from artictwin.twin.replay import (
    ReplayController,
    load_replay_config,
    load_replay_frames,
    replay_metrics,
)


@st.cache_data
def load_frame(_config) -> pd.DataFrame:
    return load_replay_frames(_config)


def _draw_map(frames: pd.DataFrame, replay_s: float) -> go.Figure:
    current = frames.iloc[(frames["time_s"] - replay_s).abs().argsort()[:1]]
    nearest = frames[frames["time_s"] == current["time_s"].iloc[0]]
    relative = nearest.copy()
    centre_x = relative["x_m"].median()
    centre_y = relative["y_m"].median()
    relative["x_m"] = relative["x_m"] - centre_x
    relative["y_m"] = relative["y_m"] - centre_y

    figure = go.Figure()
    colours = {
        "light": "#4C9BE8",
        "lorry_with_trailer": "#C8323C",
        "large_rigid": "#F2A541",
        "other": "#6B7280",
    }
    for group in relative["group"].dropna().unique():
        subset = relative[relative["group"] == group]
        figure.add_trace(
            go.Scatter(
                x=subset["x_m"],
                y=subset["y_m"],
                mode="markers",
                name=group,
                marker=dict(
                    size=7,
                    color=colours.get(str(group), "#6B7280"),
                ),
            )
        )
    figure.update_layout(
        title="Replay: vehicle positions (relative to the nearest frame)",
        xaxis=dict(title="East metres, relative", scaleanchor="y"),
        yaxis=dict(title="North metres, relative"),
        height=560,
        template="plotly_white",
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(orientation="h"),
    )
    return figure


def run() -> None:
    st.set_page_config(page_title="ArticTwin replay", layout="wide")
    st.title("ArticTwin replay prototype")
    st.info(
        "Replay-only view: this uses the openDD historical recording "
        "and is not connected to live Felixstowe traffic.",
    )

    config = load_replay_config()
    frames = load_frame(config)
    start = float(frames["time_s"].min())
    end = float(frames["time_s"].max())

    left, right = st.columns([1, 3])
    with left:
        st.write(f"**Site:** {config.site}")
        st.write(f"**Recording:** {config.recording}")
        playing = st.toggle("Play replay", value=False)
        playback = st.slider("Playback speed", 0.25, 4.0, config.playback_speed, 0.25)
        reset = st.button("Reset")
        timestamp = st.slider("Replay timestamp (s)", start, end, start, 0.033)

    if "controller" not in st.session_state:
        st.session_state.controller = ReplayController(start, end, playback)
    controller = st.session_state.controller
    if reset:
        controller.reset()
    controller.set_playback_speed(playback)

    if playing:
        controller.play()
    else:
        replay_timestamp = float(timestamp)
        controller.replay_s = replay_timestamp
        controller.replay_start = replay_timestamp
        controller.playing = False

    if playing:
        replay_s = controller.timestamp()
    else:
        replay_s = float(timestamp)
    dashboard = snapshot(frames, replay_s)
    time.sleep(0.01)

    metrics = replay_metrics(frames, replay_s)
    left, right = st.columns([1, 3])
    with left:
        st.metric("Replay timestamp", f"{replay_s:.2f} s")
        st.metric("Vehicles in nearest frame", metrics["vehicle_count"])
        st.metric("Mean speed", f"{metrics['mean_speed_mps']:.2f} m/s")
        st.metric("Mean gap", f"{dashboard.mean_gap_m:.2f} m")
        st.metric(
            "Frame timestamp error",
            f"{1000 * metrics['frame_timestamp_error_s']:.1f} ms",
        )
        st.metric(
            "Target error",
            f"{1000 * config.target_timestamp_error_ms:.1f} ms",
        )
        st.caption("No live TTC or collision claim is available.")
    with right:
        st.plotly_chart(_draw_map(frames, replay_s), use_container_width=True)

    if playing:
        st.rerun()
