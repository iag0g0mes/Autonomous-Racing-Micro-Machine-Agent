import unittest
from dataclasses import FrozenInstanceError
from math import pi

from autonomous_racing.circuit import Circuit
from autonomous_racing.sensors import observe


class Sensors(unittest.TestCase):
    def test_line(self):
        track = Circuit.load("circuits/C1.json")
        for y, expected in [(58, "10000"), (50, "00100"), (42, "00001"),
                            (63, "00000"), (52, "01100")]:
            obs = observe(track, 340+y*1j, 0)
            self.assertEqual(obs.line, tuple(map(int, expected)))
        self.assertEqual(observe(track, 622+220j, pi/2).line, (1, 0, 0, 0, 0))
        self.assertEqual(obs.__slots__, ("line", "distances"))
        with self.assertRaises(FrozenInstanceError):
            obs.line = ()
