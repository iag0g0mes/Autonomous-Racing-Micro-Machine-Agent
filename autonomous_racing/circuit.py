"""Closed centerline and its visible paint. Complex numbers encode x + y*j."""
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .geometry import EPS, Box, distance, dot, edges, point, projection, separation

RADIUS = 6


@dataclass(frozen=True)
class Gate:
    a: complex
    b: complex
    forward: complex

    def side(self, p):
        value = dot(p - self.a, self.forward)
        return 0 if abs(value) < EPS else value

    def contains(self, p):
        return distance(p, self.a, self.b) <= EPS


class Circuit:
    def __init__(self, data: dict):
        self.name = data["id"]
        self.width = data["road_half_width"]
        self.ink = data["line_width"]
        if not (0 < self.ink < self.width < math.inf and self.width > RADIUS):
            raise ValueError("Larguras inválidas")
        self.obstacles = tuple(Box(point(o["min"]), point(o["max"]))
                               for o in data.get("obstacles", []))
        self.points = tuple(map(point, data["nominal"]))
        self.edges = edges(self.points)
        if len(set(self.points)) != len(self.points) or len(self.points) < 3:
            raise ValueError("Vértices inválidos")

        self.boundary = self._road_edges()
        self.length = sum(abs(b-a) for a, b in self.edges)
        self.start = point(data["start"]["center"])
        self.heading = data["start"]["heading"]
        self.gates = tuple(Gate(point(g["a"]), point(g["b"]), point(g["forward"]))
                           for g in [*data["checkpoints"], data["finish"]])
        finish = self.gates[-1]
        if (len(self.gates) < 2 or not finish.contains(self.start)
                or self.distance(self.start) > EPS or not math.isfinite(self.heading)
                or dot(complex(math.cos(self.heading), math.sin(self.heading)), finish.forward) <= 0):
            raise ValueError("Largada inválida")
        origin = self._position(finish)
        self.origin = origin
        self.gaps = tuple(sorted((lo, hi) for lo, hi in data.get("gaps", [])))
        last = 0
        for lo, hi in self.gaps:
            if not last <= lo < hi <= self.length:
                raise ValueError("Lacunas inválidas")
            last = hi
        if self.collision(self.start, self.start):
            raise ValueError("Largada bloqueada")
        positions = [(self._position(g)-origin) % self.length for g in self.gates[:-1]]
        if any(a >= b for a, b in zip([0]+positions, positions)):
            raise ValueError("Ordem dos portões inválida")
        self.progress = [0] + [100*s/self.length for s in positions]

    @classmethod
    def load(cls, path: str | Path) -> "Circuit":
        return cls(json.loads(Path(path).read_text(encoding="utf8")))

    def _position(self, gate):
        mid = (gate.a + gate.b)/2
        if (abs(abs(gate.forward)-1) > EPS or abs(dot(gate.b-gate.a, gate.forward)) > EPS
                or abs(gate.b-gate.a) < 2*self.width):
            raise ValueError("Portão inválido")
        length = 0
        hits = []
        for a, b in self.edges:
            if distance(mid, a, b) < EPS and abs(dot(b-a, gate.forward)-abs(b-a)) < EPS:
                hits.append(length + abs(mid-a))
            elif gate.side(a)*gate.side(b) <= 0 and gate.side(a) != gate.side(b):
                t = gate.side(a)/(gate.side(a)-gate.side(b))
                if gate.contains(a + t*(b-a)):
                    raise ValueError("Portão atravessa trecho inesperado")
            length += abs(b-a)
        if len(hits) != 1:
            raise ValueError("Portão fora da linha ou invertido")
        return hits[0]

    def distance(self, p: complex) -> float:
        return min(distance(p, a, b) for a, b in self.edges)

    def _road_edges(self):
        """Straight portions of both offsets, trimmed on the inside of bends."""
        normals = [1j*(b-a)/abs(b-a) for a, b in self.edges]
        rails = []
        count = len(self.edges)
        for i, (a, b) in enumerate(self.edges):
            for j in range(i+2, count):
                if i == 0 and j == count-1:
                    continue
                if separation(a, b, *self.edges[j]) < EPS:
                    raise ValueError("Trajetória com cruzamento")
            for side in (-1, 1):
                n = side*normals[i]
                ends = []
                for p, neighbor, along in ((a, i-1, b-a), (b, (i+1)%count, a-b)):
                    other = side*normals[neighbor]
                    denom = 1 + dot(n, other)
                    if denom <= EPS:
                        raise ValueError("Inversão sobre o mesmo trecho")
                    offset = self.width*(n+other)/denom
                    ends.append(p + (offset if dot(offset, along) > 0 else self.width*n))
                if dot(ends[1]-ends[0], b-a) <= EPS:
                    raise ValueError("Curva incompatível com a largura")
                rails.append(tuple(ends))
        for a, b in rails:
            if min(separation(a, b, c, d) for c, d in self.edges) < self.width-EPS:
                raise ValueError("Trechos da pista sobrepostos")
        return tuple(rails)

    def safe(self, start: complex, end: complex) -> bool:
        # A single segment capsule covering both disks covers their convex hull.
        clearance = self.width - RADIUS + EPS
        if any(distance(start, a, b) <= clearance and distance(end, a, b) <= clearance
               for a, b in self.edges):
            return True
        # Keep substeps shorter than the diameter. Rounded outside joins are
        # convex, so their clearance is tightest at an endpoint of the sweep.
        if abs(end-start) > RADIUS:
            mid = (start+end)/2
            return self.safe(start, mid) and self.safe(mid, end)
        for p in (start, end):
            if self.distance(p) > self.width+EPS:
                return False
            for i, (v, nxt) in enumerate(self.edges):
                delta = p-v
                if (abs(delta) > clearance and abs(delta) <= self.width+EPS
                        and dot(delta, nxt-v) <= 0 and dot(delta, self.points[i-1]-v) <= 0):
                    return False
        return all(separation(start, end, a, b) >= RADIUS-EPS for a, b in self.boundary)

    def collision(self, start: complex, end: complex) -> bool:
        return any(box.touches(start, end, RADIUS) for box in self.obstacles)

    def painted(self, p: complex) -> bool:
        if not self.gaps:
            return self.distance(p) <= self.ink/2 + EPS
        best, position = math.inf, 0
        length = -self.origin
        for a, b in self.edges:
            size = abs(b-a)
            if abs(p-a) <= size+self.ink:
                t = projection(p, a, b)
                d = abs(p-(a+t*(b-a)))
                s = (length+t*size) % self.length
                if d < best-EPS or (abs(d-best) <= EPS and s < position):
                    best, position = d, s
            length += size
        return best <= self.ink/2+EPS and not any(lo <= position < hi for lo, hi in self.gaps)

    def visible_edges(self):
        """Split render segments at gap boundaries, preserving nominal edges."""
        cuts = sorted((self.origin+s) % self.length for gap in self.gaps for s in gap)
        length = 0
        for a, b in self.edges:
            size = abs(b-a)
            marks = [length] + [s for s in cuts if length < s < length+size] + [length+size]
            for lo, hi in zip(marks, marks[1:]):
                mid = ((lo+hi)/2-self.origin) % self.length
                if not any(left <= mid < right for left, right in self.gaps):
                    yield a+(b-a)*((lo-length)/size), a+(b-a)*((hi-length)/size)
            length += size
