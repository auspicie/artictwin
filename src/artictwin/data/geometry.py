"""Roundabout geometry taken from the openDD lane map."""

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass

import numpy as np
import pandas as pd

from artictwin.data.paths import RAW


@dataclass(frozen=True)
class Lane:
    points: np.ndarray  # shape (n, 2), UTM metres, in the direction of travel
    successors: tuple[int, ...]


def parse_points(text: str) -> np.ndarray:
    return np.array(re.findall(r"(-?[\d.]+) (-?[\d.]+)", text), dtype=float)


def read_map(site: str) -> pd.DataFrame:
    path = RAW / site / site / f"map_{site}" / f"map_{site}.sqlite"
    with closing(sqlite3.connect(path)) as con:
        return pd.read_sql(f'SELECT * FROM "{site}"', con)


def read_lanes(table: pd.DataFrame) -> dict[int, Lane]:
    rows = table[table["type"] == "trafficLane"]
    lanes = {}
    for identifier, geometry, successors in zip(
        rows["id"], rows["geometry"], rows["successors"], strict=True
    ):
        after = re.findall(r"\d+(?:\.\d+)?", successors) if isinstance(successors, str) else []
        lanes[int(identifier)] = Lane(parse_points(geometry), tuple(int(float(s)) for s in after))
    return lanes
