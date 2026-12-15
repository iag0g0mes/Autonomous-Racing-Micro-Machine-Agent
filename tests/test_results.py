import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame as pg

from autonomous_racing.__main__ import Episode, menu_session, prepare_episode
from autonomous_racing.agents.simple import SimpleAgent
from autonomous_racing.circuit import Circuit
from autonomous_racing.contracts import Action
from autonomous_racing.environment import Config, DT, Environment
from autonomous_racing.evaluation import EpisodeRecord, summarize
from autonomous_racing.render import RaceScreen, SIZE, View
from autonomous_racing.ui.results import REASONS
from autonomous_racing.ui.screens import ScreenManager


def press(key):
    return [pg.event.Event(kind, key=key) for kind in (pg.KEYDOWN, pg.KEYUP)]


def click(rect):
    return [pg.event.Event(kind, pos=rect.center, button=1)
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)]


class Results(unittest.TestCase):
    def setUp(self):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        self.screen = pg.display.set_mode(SIZE)

    def test_terminal_panel_matches_episode_and_freezes(self):
        for name, agent, limit, reason in (
            ("C1", SimpleAgent(), 6000, "lap_complete"),
            ("C4", SimpleAgent(), 6000, "collision"),
            ("C1", None, 6000, "off_track"),
            ("C3", SimpleAgent(), 80, "step_limit"),
        ):
            with self.subTest(reason=reason):
                track = Circuit.load(f"circuits/{name}.json")
                episode = Episode(Environment(track, Config(limit)), agent)
                while not episode.env.result.done:
                    episode.advance(Action.STRAIGHT)
                final = episode.env.snapshot()
                self.assertEqual(final.result.termination_reason, reason)
                view = View(self.screen, track, agent is None)
                manager = ScreenManager(RaceScreen(episode, view, None))
                with patch.object(view, "label", wraps=view.label) as label:
                    manager.frame([], 1)
                    labels = [call.args[0] for call in label.call_args_list]
                self.assertIn(REASONS[reason][0], labels)
                self.assertIs(view.summary.record, episode.record())
                self.assertNotIn(pg.K_c, view.buttons)
                self.assertNotIn(pg.K_m, view.buttons)
                times, events = map(dict, view.summary.rows)
                self.assertEqual(times["TEMPO SIMULADO"], f"{final.result.sim_time:.3f} s")
                self.assertEqual(times["TEMPO DE VOLTA"],
                                 times["TEMPO SIMULADO"] if final.result.success else "—")
                if reason == "step_limit":
                    self.assertEqual(events["PERDAS"], "2")
                    self.assertEqual(events["RECUPERAÇÕES"], "1")
                    self.assertEqual(events["TAXA DE RECUP."], "50.0%")
                    self.assertEqual(events["MÉDIA DE RECUP."], "0.233 s")
                elif reason == "off_track":
                    self.assertEqual(events["TAXA DE RECUP."], "0.0%")
                    self.assertEqual(events["MÉDIA DE RECUP."], "—")
                else:
                    self.assertEqual(events["TAXA DE RECUP."], "—")
                manager.frame(press(pg.K_s)+press(pg.K_p)+press(pg.K_c), 1)
                self.assertEqual(episode.env.snapshot(), final)
                self.assertFalse(manager.frame(press(pg.K_ESCAPE), 0))

    def test_interruption_replay_and_record_lifetime(self):
        rows = []
        track = Circuit.load("circuits/C3.json")
        episode, save = prepare_episode({"simple": SimpleAgent}, "simple", track,
                                        Config(80), 42, "test", rows)
        view = View(self.screen, track, False)
        manager = ScreenManager(RaceScreen(episode, view, save))
        manager.frame(press(pg.K_RETURN), 0)
        manager.frame([], DT*35)
        manager.frame(press(pg.K_p), 0)
        with patch.object(EpisodeRecord, "collect", wraps=EpisodeRecord.collect) as collect:
            manager.frame(click(view.buttons[pg.K_i]), 0)
            interrupted = view.summary.record
            self.assertEqual(interrupted.termination_reason, "interrupted")
            self.assertEqual(interrupted.line_recoveries, 1)
            self.assertEqual(summarize([interrupted])["evaluated"], 0)
            manager.frame([], 10)
            self.assertFalse(rows)
            self.assertEqual(view.focus, pg.K_r)
            manager.frame(press(pg.K_RETURN), 1)
            collect.assert_called_once()
            self.assertIs(rows[0], interrupted)
        self.assertIsNone(view.summary)
        self.assertEqual(episode.env.result.steps, 0)
        self.assertEqual(view.events, ())
        manager.frame(press(pg.K_RETURN), 0)
        manager.frame([], 2)
        self.assertEqual(view.summary.record.termination_reason, "step_limit")
        self.assertEqual(view.summary.record.line_losses, 2)
        self.assertFalse(manager.frame([pg.event.Event(pg.QUIT)], 0))
        save()  # CLI owns the final write after the window closes.
        self.assertEqual(len(rows), 2)
        self.assertIs(rows[-1], view.summary.record)

    def test_change_track_and_return_menu(self):
        enter = press(pg.K_RETURN)
        frames = [press(pg.K_DOWN)+enter, enter, enter, press(pg.K_i),
                  press(pg.K_TAB), enter, press(pg.K_DOWN), enter, enter,
                  press(pg.K_i), press(pg.K_m), [pg.event.Event(pg.QUIT)]]
        with patch("pygame.event.get", side_effect=frames), \
             patch("autonomous_racing.__main__.describe") as report:
            menu_session({"simple": SimpleAgent})
        self.assertEqual(report.call_count, 2)
        for call, name in zip(report.call_args_list, ("C1", "C2")):
            agent, rows = call.args
            self.assertEqual(agent, "simple")
            self.assertEqual(len(rows), 1)
            self.assertTrue(rows[0].scenario.startswith(name+"@"))
            self.assertEqual(rows[0].termination_reason, "interrupted")

    def test_mouse_menu_preserves_completed_result(self):
        track = Circuit.load("circuits/C1.json")
        episode = Episode(Environment(track, Config(1)), SimpleAgent())
        view = View(self.screen, track, False, menu=True)
        menu, finish = Mock(), Mock()
        manager = ScreenManager(RaceScreen(episode, view, None, menu=menu, on_finish=finish))
        manager.frame(press(pg.K_RETURN), 0)
        manager.frame([], DT)
        manager.frame(click(view.buttons[pg.K_m]), 0)
        finish.assert_called_once()
        menu.draw.assert_called_once()
        self.assertEqual(episode.env.result.termination_reason, "step_limit")
