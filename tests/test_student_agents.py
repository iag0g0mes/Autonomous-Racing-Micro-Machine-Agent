"""Smoke tests for the public interface, independent of the chosen rules."""
import unittest

from autonomous_racing.agents.model_based import ModelBasedAgent
from autonomous_racing.agents.reactive import ReactiveAgent
from autonomous_racing.contracts import Action, Observation


class StudentContracts(unittest.TestCase):
    def test_reset_and_actions(self):
        for agent in (ReactiveAgent(), ModelBasedAgent()):
            with self.subTest(agent=type(agent).__name__):
                agent.reset()
                first = Observation((0, 0, 1, 0, 0))
                action = agent.act(first)
                self.assertIsInstance(action, Action)
                self.assertIsInstance(agent.act(Observation((0,)*5, (None, 32., None))), Action)
                agent.reset()
                self.assertEqual(agent.act(first), action)

    def test_reactive_repeated_input(self):
        agent = ReactiveAgent()
        agent.reset()
        blind = Observation((0,)*5)
        first = agent.act(blind)
        agent.act(Observation((1, 0, 0, 0, 0)))
        self.assertEqual(agent.act(blind), first)

    def test_paired_csv(self):
        """The two agents must run in the same conditions without a window."""
        import csv
        from pathlib import Path
        import subprocess
        import sys
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pairs.csv"
            command = [sys.executable, "-B", "-S", "-m", "autonomous_racing",
                       "--headless", "--circuit", "circuits/C3.json",
                       "--agent", "reflex", "model", "--seed", "42",
                       "--episodes", "2", "--heading-offsets", "0", "3",
                       "--max-steps", "5", "--csv", str(path)]
            subprocess.check_output(command)
            with path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 4)
            self.assertNotEqual(rows[0]["scenario"], rows[2]["scenario"])
            for left, right in zip(rows[::2], rows[1::2]):
                self.assertEqual((left["agent"], right["agent"]), ("reflex", "model"))
                self.assertEqual(left["scenario"], right["scenario"])
                self.assertEqual(left["seed"], right["seed"])
