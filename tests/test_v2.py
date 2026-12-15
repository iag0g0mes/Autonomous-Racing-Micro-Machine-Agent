import json
import unittest
from math import pi, sqrt
from pathlib import Path

from autonomous_racing.__main__ import Episode
from autonomous_racing.agents.simple import SimpleAgent
from autonomous_racing.circuit import Circuit, RADIUS
from autonomous_racing.contracts import Action, Observation
from autonomous_racing.environment import Config, DT, Environment
from autonomous_racing.geometry import Box, distance
from autonomous_racing.sensors import RANGE, distances, observe

def episode(name, agent):
    return Episode(Environment(Circuit.load(f"circuits/{name}.json")), agent())


class GeometryTests(unittest.TestCase):
    def test_gap_boundaries_and_nominal_progress(self):
        data = json.loads(Path("circuits/C3.json").read_text())
        plain, broken = Circuit({**data, "gaps": []}), Circuit(data)
        self.assertEqual(plain.points, broken.points)
        self.assertEqual(plain.gates, broken.gates)
        self.assertEqual(plain.progress, broken.progress)
        self.assertEqual(plain.boundary, broken.boundary)
        for offset, visible in [(26.99, True), (27, False), (39.99, False), (40, True)]:
            self.assertEqual(broken.painted(broken.start+offset), visible)
        p = broken.start+21
        self.assertEqual(observe(plain, p, 0).line, (0, 0, 1, 0, 0))
        self.assertEqual(observe(broken, p, 0).line, (0,)*5)
        self.assertGreater(min(distance(p+9, a, b) for a, b in broken.visible_edges()), 2)

    def test_invalid_geometry(self):
        for changes in ({"gaps": [[20, 10]]}, {"gaps": [[1, 3], [2, 5]]},
                        {"obstacles": [{"min": [339, 49], "max": [345, 53]}]},
                        {"obstacles": [{"min": [1, 1], "max": [1, 5]}]}):
            data = json.loads(Path("circuits/C1.json").read_text())
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Circuit({**data, **changes})

    def test_nearest_inclusive_range_and_rotation(self):
        track = Circuit.load("circuits/C4.json")
        self.assertEqual(RANGE, 90)
        origin = 447+50j-RANGE
        self.assertEqual(distances(track, origin, 0), (None, RANGE, None))
        self.assertEqual(distances(track, origin+1, 0), (None, RANGE-1, None))
        self.assertEqual(distances(track, origin-0.1, 0), (None, None, None))
        self.assertEqual(distances(track, origin, pi/4), (RANGE, None, None))
        self.assertEqual(distances(track, origin, -pi/4), (None, None, RANGE))
        track.obstacles += (Box(origin+20-8j, origin+30+8j),)
        self.assertEqual(distances(track, origin, 0), (None, 20, None))
        self.assertEqual(distances(track, origin, -pi/2), (None, None, None))

    def test_sweep_and_tangencies(self):
        box = Box(0j, 10+10j)
        self.assertTrue(box.touches(-20+5j, 30+5j, RADIUS))
        self.assertTrue(box.touches(-20-6j, 30-6j, RADIUS))
        self.assertFalse(box.touches(-20-6.01j, 30-6.01j, RADIUS))
        # Rounded clearance at the corner, not an expanded square.
        self.assertFalse(box.touches(-5-5j, -4.9-5j, RADIUS))
        corner = -complex(1, 1)*RADIUS/sqrt(2)
        self.assertTrue(box.touches(corner, corner, RADIUS))
        self.assertEqual(box.ray(-20+0j, 1, 60), 20)

    def test_collision_beats_exit_and_limit_even_without_ray_hit(self):
        track = Circuit.load("circuits/C1.json")
        # Side contact outside all three forward beams.
        track.obstacles = (Box(334+84j, 335+84.5j),)
        env = Environment(track, Config(1))
        env.reset()
        env.center, env.heading = 340+80j, pi/2
        self.assertFalse(track.collision(env.center, env.center))
        self.assertFalse(track.safe(env.center, env.center+1j))
        self.assertEqual(distances(track, env.center, env.heading), (None,)*3)
        result = env.step(Action.STRAIGHT)
        self.assertEqual(result.termination_reason, "collision")
        self.assertFalse(result.success)
        with self.assertRaises(RuntimeError):
            env.step(Action.STOP)


class Scenarios(unittest.TestCase):
    def test_continuous_technical(self):
        run = episode("C2", SimpleAgent)
        while not run.env.result.done:
            run.advance()
        self.assertTrue(run.env.result.success)
        self.assertFalse(run.env.tracker.events)

