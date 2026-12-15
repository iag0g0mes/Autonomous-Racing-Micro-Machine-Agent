"""Primitive geometric queries in track units (x + y*j)."""
import math
from dataclasses import dataclass

EPS = 1e-8


def dot(a, b):
    return (a.conjugate() * b).real


def edges(points):
    return tuple(zip(points, points[1:] + points[:1]))


def projection(p, a, b):
    d = b - a
    return max(0, min(1, dot(p - a, d) / dot(d, d)))


def distance(p, a, b):
    return abs(p - (a + projection(p, a, b) * (b - a)))


def separates(a, b, c, d):
    normal = 1j * (b-a)
    return dot(c-a, normal) * dot(d-a, normal) < 0


def separation(a, b, c, d):
    if a == b:
        return distance(a, c, d)
    if separates(a, b, c, d) and separates(c, d, a, b):
        return 0
    return min(distance(a, c, d), distance(b, c, d),
               distance(c, a, b), distance(d, a, b))


def point(pair):
    x, y = pair
    if not all(map(math.isfinite, (x, y))):
        raise ValueError("Coordenada inválida")
    return complex(x, y)


@dataclass(frozen=True)
class Box:
    low: complex
    high: complex

    def __post_init__(self):
        if self.low.real >= self.high.real or self.low.imag >= self.high.imag:
            raise ValueError("Caixa sem área positiva")

    def ray(self, origin: complex, direction: complex, limit: float) -> float | None:
        # Clip the parameter interval independently against both axis slabs.
        enter, leave = 0., limit
        for axis in ("real", "imag"):
            p, v, lo, hi = (getattr(z, axis) for z in
                            (origin, direction, self.low, self.high))
            if abs(v) < EPS:
                if not lo-EPS <= p <= hi+EPS:
                    return None
                continue
            a, b = (lo-p)/v, (hi-p)/v
            enter, leave = max(enter, min(a, b)), min(leave, max(a, b))
            if enter > leave + EPS:
                return None
        return min(enter, limit)

    def touches(self, start: complex, end: complex, radius: float) -> bool:
        a, c = self.low, self.high
        if a.real <= start.real <= c.real and a.imag <= start.imag <= c.imag:
            return True
        corners = (a, complex(a.real, c.imag), c, complex(c.real, a.imag))
        return any(separation(start, end, p, q) <= radius+EPS for p, q in edges(corners))
