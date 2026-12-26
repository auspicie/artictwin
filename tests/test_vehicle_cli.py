from pathlib import Path

from artictwin.vehicle.cli import main, write_demo
from artictwin.vehicle.turning import turning_report


def test_vehicle_report_reaches_the_cli():
    report = turning_report(20, 5, 2, 0.05)
    assert report.tractor_radius_m > 10
    assert report.left_radius_m > 10


def test_vehicle_cli_report_prints_json(capsys):
    assert main(["report", "--steering", "20"]) == 0
    text = capsys.readouterr().out
    assert '"steering_deg": 20.0' in text
    assert '"tractor_radius_m"' in text


def test_vehicle_demo_can_be_written(tmp_path):
    output = tmp_path / "vehicle.png"
    write_demo(str(output), 20)
    assert Path(output).exists()
    assert output.stat().st_size > 1_000
