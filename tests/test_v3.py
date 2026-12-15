import csv
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from autonomous_racing.__main__ import Episode, conditions
from autonomous_racing.circuit import Circuit
from autonomous_racing.contracts import Action, Observation
from autonomous_racing.environment import DT, Environment, StepResult
from autonomous_racing.evaluation import EpisodeRecord, LineEvent, LineTracker, summarize, write_csv


def record(key, reason, steps, events=()):
    progress = 100 if reason == "lap_complete" else 0
    result = StepResult(Observation((0, 0, 1, 0, 0)), steps, progress, reason)
    return EpisodeRecord.collect("probe", key, None, result, list(events))


class Metrics(unittest.TestCase):
    def test_lap_and_safety_denominators(self):
        lap = record("a", "lap_complete", 720)
        crash = record("b", "collision", 240)
        stats = summarize([lap, crash])
        self.assertEqual(stats["completion_rate"], .5)
        self.assertEqual(stats["mean_lap_s"], 12)
        self.assertEqual(stats["mean_progress_pct"], 50)
        self.assertEqual(crash.sim_time, 4)
        rows = [lap, crash, record("c", "off_track", 5), record("d", "step_limit", 720)]
        stats = summarize(rows+[replace(lap, seed=7), record("e", "interrupted", 20)])
        self.assertEqual(stats["evaluated"], 4)
        self.assertEqual(stats["collision_rate"], .25)
        self.assertEqual(stats["off_track_rate"], .25)
        self.assertIsNone(summarize([crash])["mean_lap_s"])
        self.assertIsNone(summarize([])["completion_rate"])

    def test_open_losses_and_weighted_mean(self):
        tracker = LineTracker()
        for i, bit in enumerate([0, 0, 1, 0, 1, 1, 0], 1):
            tracker.update(i, bool(bit), DT)
        one = record("a", "step_limit", 7, tracker.events)
        self.assertEqual(summarize([one])["recovery_rate"], .5)
        self.assertEqual(one.mean_recovery_time, 5*DT)
        tracker = LineTracker()
        for i, bit in enumerate([0, 1, 1, 0, 1, 1], 1):
            tracker.update(i, bool(bit), DT)
        two = record("b", "lap_complete", 6, tracker.events)
        stats = summarize([one, two])
        self.assertEqual(stats["recovery_rate"], .75)
        self.assertAlmostEqual(stats["mean_recovery_s"], 3*DT)
        open_loss = record("c", "collision", 3, [LineEvent("loss", 2)])
        self.assertEqual(summarize([open_loss])["recovery_rate"], 0)
        self.assertIsNone(summarize([open_loss])["mean_recovery_s"])
        self.assertIsNone(summarize([record("d", "off_track", 5)])["recovery_rate"])

    def test_known_gate_distance(self):
        # Four sides of 50 u. Half a side before and after the first bend.
        circuit = Circuit(dict(id="square", road_half_width=14, line_width=4,
                               nominal=[[0, 0], [50, 0], [50, 50], [0, 50]],
                               start=dict(center=[25, 0], heading=0),
                               finish=dict(a=[25, -14], b=[25, 14], forward=[1, 0]),
                               checkpoints=[dict(a=[36, 25], b=[64, 25], forward=[0, 1])]))
        env = Environment(circuit)
        env.reset()
        for command in [Action.STRAIGHT]*6 + [Action.RIGHT]*30 + [Action.STRAIGHT]*6:
            env.step(command)
        self.assertEqual(env.result.progress, 25)
        env.crossings.advance(50+24j, 50+26j)
        self.assertEqual(env.step(Action.STOP).progress, 25)
        self.assertEqual(env.result.sim_time, 43*DT)

    def test_blank_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"one.csv"
            write_csv(path, [record("a", "interrupted", 0)])
            with path.open(newline="", encoding="utf8") as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(row["seed"], "")
            self.assertEqual(row["mean_recovery_time"], "")
            self.assertEqual(row["success"], "0")


class Experiment(unittest.TestCase):
    def test_public_observation_and_controlled_offsets(self):
        class Spy:
            def reset(self):
                self.inputs = []

            def act(self, observation):
                self.inputs.append(observation)
                return Action.STRAIGHT

        tracks = list(conditions(Path("circuits/C4.json"), [0, 3], 3, 42, 100))
        self.assertNotEqual(tracks[0][1].heading, tracks[1][1].heading)
        self.assertEqual(tracks[0][0], tracks[2][0])
        for _, circuit in tracks:
            self.assertTrue(circuit.obstacles)
            spy = Spy()
            episode = Episode(Environment(circuit), spy, 42)
            for _ in range(50):
                episode.advance()
            for obs in spy.inputs:
                self.assertIs(type(obs), Observation)
                self.assertEqual(obs.__slots__, ("line", "distances"))
                self.assertEqual(len(obs.line), 5)
                self.assertEqual(len(obs.distances), 3)
                self.assertTrue(all(type(v) is int for v in obs.line))
                self.assertTrue(all(v is None or type(v) is float for v in obs.distances))

    def test_identical_trials_are_not_independent(self):
        out = subprocess.check_output([sys.executable, "-B", "-S", "-m", "autonomous_racing",
                                       "--headless", "--max-steps", "5", "--episodes", "3",
                                       "--seed", "99"], text=True)
        self.assertIn("records=3 evaluated=1", out)
        self.assertEqual(out.count("step_limit steps=5"), 3)

