import json
import unittest
from pathlib import Path

from autonomous_racing.circuit import Circuit


class CircuitTests(unittest.TestCase):
    def test_invalid(self):
        for field in ("start", "forward", "nominal", "order"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = json.loads(Path("circuits/C1.json").read_text())
                if field == "start":
                    data["start"]["center"] = [0, 0]
                elif field == "forward":
                    data["finish"]["forward"] = [-1, 0]
                elif field == "nominal":
                    data["nominal"][0] = data["nominal"][2]
                else:
                    data["checkpoints"].reverse()
                Circuit(data)

    def test_disk_and_sweep(self):
        track = Circuit.load("circuits/C1.json")
        for y in (20, 80):
            self.assertTrue(track.safe(300+y*1j, 340+y*1j))
        for y in (19.99, 80.01):
            self.assertFalse(track.safe(track.start, 340+y*1j))
        self.assertFalse(track.safe(track.start, 340+390j))
