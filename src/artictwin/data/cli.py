"""Command line entry point for the Phase 1 data pipeline."""

import argparse
from collections.abc import Callable

from artictwin.data import clean, download, figures, gaps, load, motion, passages, split, traffic

STEPS: dict[str, tuple[str, Callable[[], None]]] = {
    "download": ("download and verify openDD", download.run),
    "load": ("convert openDD to tidy tables", load.run),
    "clean": ("remove false trailers and group vehicles", clean.run),
    "motion": ("check movement and exclude faulty tracks", motion.run),
    "split": ("verify the locked data split", split.run),
    "passages": ("find entries, exits and conflicts", passages.run),
    "traffic": ("measure flows, routes, speeds and headways", traffic.run),
    "gaps": ("measure accepted and rejected gaps", gaps.run),
    "figures": ("draw the report charts", figures.run),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="artictwin-data", description=__doc__)
    commands = parser.add_subparsers(dest="step", required=True)
    commands.add_parser("all", help="run every step in order")
    for name, (text, _) in STEPS.items():
        commands.add_parser(name, help=text)
    step = parser.parse_args(argv).step
    for name in STEPS if step == "all" else [step]:
        print(f"== {name}")
        STEPS[name][1]()
    return 0
