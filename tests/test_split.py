from artictwin.data.load import sites
from artictwin.data.split import load_split, make_split


def test_split_depends_on_the_seed_and_not_on_input_order():
    names = [f"rdb7_{i}" for i in range(20)]
    assert make_split(names, 0.7, 1) == make_split(names[::-1], 0.7, 1)
    assert make_split(names, 0.7, 1) != make_split(names, 0.7, 2)


def test_locked_split_uses_every_recording_exactly_once():
    groups = load_split()
    everything = [r for recordings in groups.values() for r in recordings]
    assert len(everything) == len(set(everything)) == sum(s["recordings"] for s in sites().values())
    assert not set(groups["calibration"]) & set(groups["test"])
    assert len(groups["calibration"]) == 40 and len(groups["test"]) == 17
