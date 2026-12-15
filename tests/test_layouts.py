"""Geometric and perceptual invariants of the revised catalogue."""
import math
import unittest
from cmath import rect

from autonomous_racing.circuit import Circuit, RADIUS
from autonomous_racing.environment import DT, SPEED, TURN, Environment
from autonomous_racing.geometry import distance, projection, separation
from autonomous_racing.sensors import RANGE, distances


def load(name):
    return Circuit.load(f"circuits/{name}.json")


class Layouts(unittest.TestCase):
    def test_clearance_and_turns(self):
        minimum = SPEED*DT/(2*math.sin(TURN/2))
        for name in ("C1", "C2", "C3", "C3-mirror", "C4"):
            with self.subTest(name=name):
                t = load(name)  # Validates crossings, inner rails and gate order.
                env = Environment(t)
                env.reset()
                self.assertLess(t.length, env.config.max_steps*SPEED*DT)
                self.assertLess(abs(rect(1, t.heading)-t.gates[-1].forward), 1e-8)
                for i, progress in enumerate(t.progress):
                    self.assertAlmostEqual(progress, 25*i, delta=1)
                s = 0
                segments = []
                for i, (a, b) in enumerate(t.edges):
                    prev = t.points[i-1]
                    sine = abs(((a-prev)/(b-a)).imag)*abs(b-a)/abs(a-prev)
                    if sine > 1e-8:
                        self.assertGreater(abs(b-prev)/(2*sine), minimum)
                    end = s+abs(b-a)
                    for lo, hi, c, d in segments:
                        if min(s-hi, t.length-end+lo) > 4*t.width:
                            self.assertGreater(separation(a, b, c, d), 2*t.width)
                    segments.append((s, end, a, b))
                    s = end

    def test_reflection(self):
        a, b = load("C3"), load("C3-mirror")

        def check(p, q):
            self.assertLess(abs(p.conjugate()+440j-q), 1e-7)

        check(a.start, b.start)
        self.assertEqual(a.heading, -b.heading)
        self.assertEqual((a.width, a.ink, a.gaps), (b.width, b.ink, b.gaps))
        self.assertAlmostEqual(a.length, b.length)
        for p, q in zip(a.points, b.points, strict=True):
            check(p, q)
        for g, h in zip(a.gates, b.gates, strict=True):
            check(g.a, h.a)
            check(g.b, h.b)
            self.assertEqual(g.forward.conjugate(), h.forward)
        for (p, q), (r, s) in zip(a.visible_edges(), b.visible_edges(), strict=True):
            check(p, r)
            check(q, s)
        # Reflection swaps the two offsets of each edge.
        for i, (p, q) in enumerate(a.boundary):
            r, s = b.boundary[i ^ 1]
            check(p, r)
            check(q, s)

    def test_boxes_on_straights(self):
        for name, count in (("C4", 2),):
            t = load(name)
            self.assertEqual(len(t.obstacles), count)
            offsets = []
            for box in t.obstacles:
                center = (box.low+box.high)/2
                self.assertEqual(box.high-box.low, 16+16j)
                self.assertGreater(t.width-t.distance(center)-8, 2*RADIUS)
                a, b = min(t.edges, key=lambda edge: distance(center, *edge))
                direction = (b-a)/abs(b-a)
                line = a+(b-a)*projection(center, a, b)
                offsets.append(round(((center-line)/direction).imag))
                approach = line-direction*(8+RANGE)
                self.assertLess(t.distance(approach), 1e-7)
                self.assertTrue(t.safe(approach, approach))
                self.assertAlmostEqual(distances(t, approach, math.atan2(direction.imag, direction.real))[1], RANGE)
            self.assertEqual(set(offsets), {0})


class GapDistribution(unittest.TestCase):
    def test_windows_and_painted_length(self):
        for name, count, groups in (("C3", 19, [4, 3, 3]), ("C3-mirror", 19, [4, 3, 3])):
            with self.subTest(name=name):
                track = load(name)
                self.assertEqual(len(track.gaps), count)
                lengths = [b-a for a, b in track.gaps]
                self.assertGreaterEqual(max(lengths), 65)
                painted = sum(abs(b-a) for a, b in track.visible_edges())
                self.assertAlmostEqual(painted + sum(lengths), track.length)
                runs = [1]
                for (_, end), (start, _) in zip(track.gaps, track.gaps[1:]):
                    self.assertGreaterEqual(start-end, 6)
                    if start-end <= 12:
                        runs[-1] += 1
                    else:
                        runs.append(1)
                self.assertEqual([size for size in runs if size > 1], groups)
