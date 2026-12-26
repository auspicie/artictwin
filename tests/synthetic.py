"""A made-up four-arm roundabout shared by several tests."""

import numpy as np

from artictwin.data.geometry import Lane

LANE_R, GIVE_WAY_R = 17.0, 20.0


def on_circle(radius, degrees):
    a = np.radians(degrees)
    return np.c_[radius * np.cos(a), radius * np.sin(a)]


def four_arm_lanes():
    """Arms at 0, 90, 180 and 270 degrees. Exits leave 15 degrees before each arm, entries join 15 after."""
    lanes = {}
    for k in range(4):
        arm = 90 * k
        lanes[k] = Lane(on_circle(LANE_R, np.linspace(arm - 15, arm + 15, 9)), (4 + k,))
        lanes[4 + k] = Lane(
            on_circle(LANE_R, np.linspace(arm + 15, arm + 75, 9)), ((k + 1) % 4, 12 + (k + 1) % 4)
        )
        lanes[8 + k] = Lane(np.vstack([on_circle(60, [arm + 3]), on_circle(LANE_R, [arm + 15])]), (4 + k,))
        lanes[12 + k] = Lane(np.vstack([on_circle(LANE_R, [arm - 15]), on_circle(60, [arm - 3])]), ())
    return lanes
