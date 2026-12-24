import pandas as pd

from artictwin.data.clean import clean


def track(name, label, x=0.0, length=4.5, trailer_ids=None, frames=20):
    return pd.DataFrame(
        {
            "recording": "r1",
            "track_id": f"r1_{name}",
            "frame": range(frames),
            "x_m": [x + i for i in range(frames)],
            "y_m": 0.0,
            "label": label,
            "length_m": length,
            "trailer_ids": pd.array([trailer_ids] * frames, dtype="string"),
        }
    )


def cleaned(*tracks):
    out, summary = clean(pd.concat(tracks, ignore_index=True))
    return out.drop_duplicates("track_id").set_index("track_id"), summary


def test_mirrored_trailer_is_removed_and_its_lorry_marked():
    out, summary = cleaned(
        track("lorry", "Heavy Vehicle", length=3.0, trailer_ids="2"), track("2", "Trailer", length=3.0)
    )
    assert list(out.index) == ["r1_lorry"]
    assert out.loc["r1_lorry", "group"] == "lorry_with_trailer"
    assert out.loc["r1_lorry", "cab_only"]
    assert summary["trailer_copies_removed"] == 1


def test_genuine_trailer_and_normal_car_are_kept():
    out, summary = cleaned(
        track("lorry", "Heavy Vehicle", x=10, length=6.0, trailer_ids="2"),
        track("2", "Trailer", length=12.0),
        track("car", "Car", x=50),
    )
    assert out["group"].to_dict() == {
        "r1_lorry": "lorry_with_trailer",
        "r1_2": "trailer",
        "r1_car": "light",
    }
    assert summary["genuine_trailers_kept"] == 1


def test_only_the_shorter_of_two_overlapping_tracks_is_removed():
    out, _ = cleaned(track("a", "Car"), track("b", "Car", x=0.05, frames=10), track("c", "Car", x=30))
    assert set(out.index) == {"r1_a", "r1_c"}


def test_long_vehicle_is_grouped_by_length_when_its_label_is_doubtful():
    out, summary = cleaned(track("v", "Medium Vehicle", length=9.0))
    assert out.loc["r1_v", "group"] == "large_rigid"
    assert summary["length_suspect_by_label"] == {"Medium Vehicle": 1}
