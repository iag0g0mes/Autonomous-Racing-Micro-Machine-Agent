import unittest
from cmath import rect

from autonomous_racing.circuit import Circuit
from autonomous_racing.contracts import Action
from autonomous_racing.environment import Config, Crossings, DT, Environment, TURN


class Dynamics(unittest.TestCase):
    def setUp(self):
        self.track = Circuit.load("circuits/C1.json")
        self.env = Environment(self.track)

    def test_reset(self):
        with self.assertRaises(RuntimeError):
            self.env.step(Action.STOP)
        obs = self.env.reset(seed=42)
        initial = self.env.snapshot()
        self.assertEqual(initial.center, 340+50j)
        self.assertEqual(initial.passed, 0)
        self.assertEqual(initial.result.sim_time, 0)
        self.assertEqual(obs.line, (0, 0, 1, 0, 0))
        self.env.step(Action.RIGHT)
        self.env.reset(seed=42)
        self.assertEqual(self.env.snapshot(), initial)

    def test_actions(self):
        for action, angle in [(Action.LEFT, -TURN), (Action.RIGHT, TURN), (Action.STRAIGHT, 0)]:
            self.env.reset()
            self.env.step(action)
            self.env.step(Action.STOP)
            self.assertEqual(self.env.heading, angle)
            self.assertAlmostEqual(self.env.center, self.track.start + rect(1, angle))
            self.env.step(Action.STRAIGHT)
            result = self.env.step(Action.STRAIGHT)
            self.assertAlmostEqual(self.env.center, self.track.start + rect(3, angle))
            self.assertEqual(result.sim_time, 4*DT)

    def test_invalid_and_interrupt(self):
        self.env.reset()
        initial = self.env.snapshot()
        with self.assertRaises(ValueError):
            self.env.step("STOP")
        self.assertEqual(initial, self.env.snapshot())
        self.assertEqual(self.env.interrupt().termination_reason, "interrupted")
        self.assertEqual(self.env.result.steps, 0)

    def test_limit_freeze(self):
        env = Environment(self.track, Config(2))
        env.reset()
        env.step(Action.STOP)
        self.assertEqual(env.step(Action.STOP).termination_reason, "step_limit")
        last = env.snapshot()
        with self.assertRaises(RuntimeError):
            env.step(Action.LEFT)
        self.assertEqual(env.snapshot(), last)
        env.reset()
        self.assertFalse(env.result.done)

    def test_leave(self):
        self.env.reset()
        for _ in range(600):
            if self.env.step(Action.STRAIGHT).done:
                break
        self.assertEqual(self.env.result.termination_reason, "off_track")

    def test_ports(self):
        counter = Crossings(self.track)
        start = self.track.start
        self.assertFalse(counter.advance(start-1, start+1))
        self.assertFalse(counter.advance(341+390j, 339+390j))
        p = 630+220j
        counter.advance(p+1j, p-1j)
        counter.advance(p-1j, p)
        counter.advance(p, p-1j)
        counter.advance(500+219j, 500+221j)
        self.assertEqual(counter.passed, 0)
        counter.advance(p-1j, p)
        counter.advance(p, p)
        counter.advance(p, p+1j)
        counter.advance(p-1j, p+1j)
        self.assertEqual(counter.passed, 1)
        self.assertFalse(counter.advance(start-1, start+1))
        counter.advance(341+390j, 339+390j)
        counter.advance(50+221j, 50+219j)
        self.assertFalse(counter.advance(start+1, start-1))
        self.assertTrue(counter.advance(start-1, start+1))
