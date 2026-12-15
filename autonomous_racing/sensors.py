from cmath import rect
from math import pi

from .circuit import Circuit
from .contracts import Observation

RANGE = 90.0  # Inclusive, in track units.
ANGLES = (-pi/4, 0, pi/4)


def points(center: complex, heading: float) -> tuple[complex, ...]:
    front = rect(1, heading)
    return tuple(center + front * complex(9, offset) for offset in (-8, -4, 0, 4, 8))


def distances(track: Circuit, center: complex, heading: float) -> tuple[float | None, ...]:
    readings = []
    for angle in ANGLES:
        direction = rect(1, heading+angle)
        hits = (box.ray(center, direction, RANGE) for box in track.obstacles)
        readings.append(min((d for d in hits if d is not None), default=None))
    return tuple(readings)


def observe(track: Circuit, center: complex, heading: float) -> Observation:
    line = tuple(int(track.painted(p)) for p in points(center, heading))
    return Observation(line, distances(track, center, heading))
