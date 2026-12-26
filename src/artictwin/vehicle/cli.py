"""Command line interface for the low-speed vehicle model."""

import argparse
import json
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .kinematics import TractorTrailerConfig
from .sweep import simulate_maneuver
from .turning import turning_report


def write_demo(output: str, steering_deg: float = 20.0) -> None:
    config = TractorTrailerConfig()
    maneuvers = (
        ("Left", simulate_maneuver(5.0, math.radians(steering_deg), 6.0, 0.05, config)),
        ("Straight", simulate_maneuver(5.0, 0.0, 6.0, 0.05, config)),
        ("Right", simulate_maneuver(5.0, math.radians(-steering_deg), 6.0, 0.05, config)),
    )

    fig, axes = plt.subplots(1, 3, figsize=(12, 4), layout="constrained")
    for ax, (title, points) in zip(axes, maneuvers, strict=True):
        for i, point in enumerate(points):
            if i % 20 != 0:
                continue
            t = point.tractor_box.corners_m
            ax.fill(
                [p.x_m for p in (*t, t[0])],
                [p.y_m for p in (*t, t[0])],
                color="#4C9BE8",
                alpha=0.15,
            )
            r = point.trailer_box.corners_m
            ax.fill(
                [p.x_m for p in (*r, r[0])],
                [p.y_m for p in (*r, r[0])],
                color="#C8323C",
                alpha=0.15,
            )
        ax.plot(
            [p.state.x_m for p in points],
            [p.state.y_m for p in points],
            color="black",
            label="tractor rear axle",
        )
        ax.plot(
            [p.hitch.x_m for p in points],
            [p.hitch.y_m for p in points],
            color="#C8323C",
            linestyle="--",
            label="hitch",
        )
        ax.set(title=title, aspect="equal")
        ax.legend(frameon=False, fontsize=8)
    fig.savefig(output, dpi=120, bbox_inches="tight")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="artictwin-vehicle")
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report", help="print one turning-envelope report")
    report.add_argument("--steering", type=float, default=20.0)
    demo = commands.add_parser("demo", help="draw left, straight and right runs")
    demo.add_argument("--output", default="vehicle_demo.png")
    demo.add_argument("--steering", type=float, default=20.0)

    args = parser.parse_args(argv)
    if args.command == "report":
        print(json.dumps(turning_report(args.steering).as_dict(), indent=2))
    else:
        write_demo(args.output, args.steering)
        print(args.output)
    return 0
