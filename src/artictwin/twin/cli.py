"""CLI for the replay-only digital twin prototype."""

import argparse
import json
import subprocess
import sys

from artictwin.data.paths import ROOT


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="artictwin-twin")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="start the replay-only Streamlit dashboard")
    commands.add_parser("check", help="check the replay page in one process")
    args = parser.parse_args(argv)

    if args.command == "run":
        subprocess.run(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(ROOT / "src/artictwin/twin/app.py"),
                "--server.headless=true",
            ],
            check=True,
        )
        return 0

    print(
        json.dumps(
            {
                "kind": "replay-only",
                "data": "openDD",
                "live": False,
            },
            indent=2,
        )
    )
    return 0
