import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from artictwin.data.load import COLUMNS, FPS, clean_ids, read_site, tidy


def raw_rows(**changes):
    row = dict.fromkeys(COLUMNS, 1.0) | {"OBJID": 7, "CLASS": "Car", "TRAILER_ID": None}
    rows = [row | {"TIMESTAMP": i / FPS} for i in range(3)]
    return pd.DataFrame(rows).assign(**changes)


def test_same_object_number_in_two_recordings_gives_two_tracks(tmp_path):
    database = tmp_path / "site.sqlite"
    with closing(sqlite3.connect(database)) as con:
        raw_rows().to_sql("rdb7_1", con, index=False)
        raw_rows().to_sql("rdb7_2", con, index=False)
    df = read_site(database, "rdb7")
    assert set(df["track_id"]) == {"rdb7_1_7", "rdb7_2_7"}
    assert df["frame"].tolist() == [0, 1, 2, 0, 1, 2]


def test_text_numbers_are_converted():
    df = tidy(raw_rows(V="4.5"), "rdb7", "rdb7_1")
    assert df["speed_mps"].tolist() == [4.5] * 3


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (raw_rows().drop(columns="LENGTH"), "missing columns"),
        (raw_rows(CLASS="Truck"), "unknown labels"),
        (raw_rows(UTM_X=None), "missing values"),
    ],
)
def test_bad_input_is_rejected(raw, message):
    with pytest.raises(ValueError, match=message):
        tidy(raw, "rdb7", "rdb7_1")


@pytest.mark.parametrize(
    ("value", "expected"), [(None, None), (94.0, "94"), ("94", "94"), ("77672, 77673", "77672,77673")]
)
def test_trailer_ids_are_normalised(value, expected):
    assert clean_ids(value) == expected
