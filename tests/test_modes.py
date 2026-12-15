import os
import subprocess
import sys
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame as pg

from autonomous_racing.__main__ import Episode
from autonomous_racing.agents.simple import SimpleAgent
from autonomous_racing.circuit import Circuit
from autonomous_racing.contracts import Action
from autonomous_racing.environment import DT, Environment
from autonomous_racing.evaluation import EpisodeRecord, summarize
from autonomous_racing.render import SIZE, View, advance_frame, manual_action, run

class Modes(unittest.TestCase):
    def test_no_site_packages(self):
        out = subprocess.check_output([sys.executable, "-S", "-m", "autonomous_racing",
                                       "--headless", "--max-steps", "3"], text=True)
        self.assertIn("step_limit steps=3", out)

    def test_controls(self):
        episode = Episode(Environment(Circuit.load("circuits/C1.json")), None)
        events = [pg.event.Event(pg.KEYDOWN, key=k) for k in
                  (pg.K_RETURN, pg.K_p, pg.K_s, pg.K_r, pg.K_ESCAPE)]
        with patch("pygame.event.get", side_effect=[[e] for e in events]):
            restarted = []
            run(episode, on_restart=lambda: restarted.append(episode.env.result))
        self.assertEqual(len(restarted), 1)
        self.assertEqual(restarted[0].termination_reason, "interrupted")
        self.assertEqual(episode.env.result.termination_reason, "interrupted")
        self.assertEqual(episode.env.result.steps, 0)

    def test_scripted_keyboard_lap(self):
        # Four quarter turns of 30 x 3 degrees, spread over 141 steps.
        episode = Episode(Environment(Circuit.load("circuits/C1.json")), None)
        for length in (200, 160, 400, 160, 202):
            for _ in range(length):
                episode.advance(manual_action({pg.K_LEFT: False, pg.K_RIGHT: False,
                                               pg.K_SPACE: False}))
                if episode.env.result.done:
                    break
            if episode.env.result.done:
                break
            for i in range(141):
                right = round((i+1)*30/141) != round(i*30/141)
                episode.advance(manual_action({pg.K_LEFT: False, pg.K_RIGHT: right,
                                               pg.K_SPACE: False}))
        self.assertTrue(episode.env.result.success)

    def test_replay(self):
        track = Circuit.load("circuits/C1.json")
        manual = Episode(Environment(track), None)
        agent = SimpleAgent()
        key = {Action.LEFT: pg.K_LEFT, Action.RIGHT: pg.K_RIGHT,
               Action.STOP: pg.K_SPACE, Action.STRAIGHT: None}
        history = []
        while not manual.env.result.done:
            selected = key[agent.act(manual.observation)]
            manual.advance(manual_action({k: k == selected for k in key.values()}))
            history.append(manual.env.snapshot())
        self.assertTrue(history[-1].result.success)
        self.check_replay(track, SimpleAgent, history, manual.env.tracker.events)

    def check_replay(self, track, policy, history, events):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        view = View(pg.display.set_mode(SIZE), track, False)

        class Replay(Episode):
            def advance(self, manual=None):
                result = super().advance(manual)
                snapshots.append(self.env.snapshot())
                return result

        for fps in (30, 120):
            snapshots = []
            episode = Replay(Environment(track), policy())
            balance = 0
            for frame in range(fps*(int(len(history)*DT)+2)):
                balance = advance_frame(episode, balance, 1/fps)
                view.draw(episode.env.snapshot(), "EM PISTA", frame % 2)
                if episode.env.result.done:
                    break
            self.assertEqual(snapshots, history)

            self.assertEqual(episode.env.tracker.events, events)
            reference = EpisodeRecord.collect(policy.__name__, track.name, None,
                                              history[-1].result, events)
            rendered = EpisodeRecord.collect(policy.__name__, track.name, None,
                                             episode.env.result, episode.env.tracker.events)
            self.assertEqual(reference, rendered)
            self.assertEqual(summarize([reference]), summarize([rendered]))

