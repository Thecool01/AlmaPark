"""Typical occupancy by hour. Used by the seed history and the simulator.

The curves model real behaviour: business centres fill up in working hours,
malls in the evening and at weekends, street parking during the day.
"""
import math

# Expected occupancy peaks (hour, height, width) per parking type.
_PEAKS = {
    "BUSINESS": [(9.5, 0.55, 2.5), (14.0, 0.35, 3.5)],
    "MALL": [(14.0, 0.30, 3.0), (19.0, 0.55, 2.5)],
    "STREET": [(12.0, 0.45, 4.0), (18.5, 0.35, 2.0)],
}
_BASE = {"BUSINESS": 0.08, "MALL": 0.10, "STREET": 0.20}


def expected_occupancy(parking_type, hour, weekday):
    """Expected share (0..1) of occupied spots for an hour (float) and weekday (0 = Monday)."""
    value = _BASE.get(parking_type, 0.15)
    for center, height, width in _PEAKS.get(parking_type, _PEAKS["STREET"]):
        value += height * math.exp(-((hour - center) ** 2) / (2 * width ** 2))
    if weekday >= 5:
        if parking_type == "BUSINESS":
            value *= 0.35
        elif parking_type == "MALL":
            value *= 1.25
    return max(0.02, min(0.98, value))
