import unittest

from autonomous_racing.circuit import Circuit
from autonomous_racing.contracts import Action
from autonomous_racing.environment import Config, DT, Environment
from autonomous_racing.evaluation import LineEvent, LineTracker


class LineEvents(unittest.TestCase):
    def test_intermittent_recovery(self):
        tracker = LineTracker()
        for step, bit in enumerate((0, 0, 1, 0, 1, 1, 0), 1):
            tracker.update(step, bool(bit), DT)
        self.assertEqual(tracker.events, [LineEvent("loss", 1),
                                         LineEvent("recovery", 6, 5*DT),
                                         LineEvent("loss", 7)])
        self.assertEqual(tracker.lost_at, 7)

    def test_terminal_reading_and_interrupt(self):
        env = Environment(Circuit.load("circuits/C3.json"), Config(32))
        for steps in (31, 32):
            env.reset()
            for _ in range(steps):
                env.step(Action.STRAIGHT)
            if steps == 31:
                env.interrupt()
                self.assertEqual(env.tracker.events, [LineEvent("loss", 18)])
            else:
                self.assertEqual(env.result.termination_reason, "step_limit")
                self.assertEqual(env.tracker.events[-1], LineEvent("recovery", 32, 14*DT))
