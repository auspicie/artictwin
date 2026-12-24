import pytest

from artictwin.data import cli


def test_all_runs_every_step_in_order(monkeypatch):
    ran = []
    monkeypatch.setattr(
        cli, "STEPS", {"one": ("", lambda: ran.append(1)), "two": ("", lambda: ran.append(2))}
    )
    assert cli.main(["all"]) == 0
    assert ran == [1, 2]


def test_unknown_step_is_rejected():
    with pytest.raises(SystemExit):
        cli.main(["nonsense"])
