"""Command line entry point for the SUMO simulation (Phase 2)."""

import argparse
import subprocess

from artictwin.data.paths import INTERIM
from artictwin.data.split import CALIBRATION_SITE, load_split
from artictwin.sim import calibrate, figures, validate
from artictwin.sim.demand import make_demand
from artictwin.sim.network import BIN
from artictwin.sim.simulate import BEHAVIOUR, write_scenario


def view() -> None:
    """Open one unseen recording in SUMO's own window."""
    recording = load_split()["test"][0]
    demand, _, _ = make_demand(CALIBRATION_SITE, [recording])
    network, routes = write_scenario(
        CALIBRATION_SITE, demand, calibrate.load_drivers(), 1, INTERIM / "sumo" / "view"
    )
    command = [BIN / "sumo-gui", "--net-file", network, "--route-files", routes, "--delay", "100", *BEHAVIOUR]
    print(f"Showing {recording}. Press the green arrow to start, and close the window to finish.")
    subprocess.run(command, check=True)


STEPS = {
    "calibrate": ("tune the drivers to the calibration recordings (about 30 minutes)", calibrate.run),
    "validate": ("test the tuned drivers against the pass marks", validate.run),
    "figures": ("draw the validation charts", figures.run),
    "view": ("watch one recording in the SUMO window", view),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="artictwin-sim", description=__doc__)
    commands = parser.add_subparsers(dest="step", required=True)
    for name, (text, _) in STEPS.items():
        commands.add_parser(name, help=text)
    STEPS[parser.parse_args(argv).step][1]()
    return 0
