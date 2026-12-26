"""Command line interface for short Phase 4 training."""

import argparse
import json

from artictwin.data.paths import RESULTS

from .experiments import run_experiment
from .train import train


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="artictwin-marl")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("train", help="train a short shared-policy PPO batch")
    run.add_argument("--steps", type=int, default=20000)
    run.add_argument("--seed", type=int)
    commands.add_parser("experiment", help="run the five-seed fixed-policy experiment")
    args = parser.parse_args(argv)

    if args.command == "experiment":
        print(json.dumps(run_experiment(), indent=2))
        print(RESULTS / "experiments.json")
        return 0
    summary = train(args.steps, args.seed)
    print(json.dumps(summary.as_dict(), indent=2))
    print(RESULTS / "marl.json")
    return 0
