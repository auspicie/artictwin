import subprocess
from pathlib import Path

import sumo


def test_pinned_sumo_version_runs():
    program = Path(sumo.SUMO_HOME) / "bin" / "sumo"
    result = subprocess.run([program, "--version"], capture_output=True, text=True, check=True)
    assert "1.29.0" in result.stdout
