import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame as pg

from autonomous_racing.__main__ import Circuit, Environment, Episode, menu_session
from autonomous_racing.contracts import Action
from autonomous_racing.environment import DT
from autonomous_racing.render import RaceScreen, View
from autonomous_racing.ui.menu import MainMenu
from autonomous_racing.ui.screens import ScreenManager, logical_event, viewport
from autonomous_racing.ui.selector import CircuitSelector
from autonomous_racing.ui.theme import SIZE


def key(code):
    return pg.event.Event(pg.KEYDOWN, key=code)


def click(rect):
    return [pg.event.Event(kind, button=1, pos=rect.center)
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)]


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        self.canvas = pg.display.set_mode(SIZE)
        self.menu = MainMenu(self.canvas, ("simple",))

    def test_viewport_and_clicks(self):
        for size in (SIZE, (800, 600), (1280, 720), (1366, 768)):
            with self.subTest(size=size):
                area = viewport(size)
                self.assertTrue(pg.Rect((0, 0), size).contains(area))
                self.assertLess(abs(area.w*SIZE[1]/SIZE[0]-area.h), 1)
                motion = pg.event.Event(pg.MOUSEMOTION, pos=area.center)
                self.assertEqual(logical_event(motion, area).pos, (510, 360))
                if size != SIZE:
                    motion.pos = (0, 0)
                    self.assertEqual(logical_event(motion, area).pos, (-1, -1))
                button = self.menu.rects[3]
                pos = (area.x+round(button.centerx*area.w/SIZE[0]),
                       area.y+round(button.centery*area.h/SIZE[1]))
                for event in click(pg.Rect(pos, (0, 0))):
                    self.assertTrue(button.collidepoint(logical_event(event, area).pos))

    def test_confirmation_cancelled_when_circuit_changes(self):
        start = Mock()
        selector = CircuitSelector(self.menu, "manual", start)
        manager = ScreenManager(selector)
        manager.frame([key(pg.K_RETURN), key(pg.K_DOWN),
                       pg.event.Event(pg.KEYUP, key=pg.K_RETURN)], 0)
        self.assertEqual(selector.name, "C2")
        start.assert_not_called()

    def test_corrupt_file_and_reselection(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root/"C1.json").write_text("{")
            (root/"C2.json").write_bytes(Path("circuits/C2.json").read_bytes())
            selector = CircuitSelector(self.menu, "manual", Mock(), root)
            manager = ScreenManager(selector)
            self.assertIn("JSON inválido na linha 1", selector.error)
            manager.frame(click(selector.rects["start"]), 0)
            selector.start.assert_not_called()
            manager.frame(click(selector.rects["C2"]), 0)
            self.assertFalse(selector.error)
            self.assertEqual(selector.mode, "manual")

    def test_invalid_action_pauses_until_reset(self):
        track = Circuit.load("circuits/C1.json")
        agent = Mock()
        agent.act.side_effect = [None, Action.STRAIGHT]
        ep = Episode(Environment(track), agent)
        view = View(self.canvas, track, False)
        record = Mock()
        manager = ScreenManager(RaceScreen(ep, view, record))
        initial = ep.env.snapshot()
        manager.frame([key(pg.K_RETURN)], 0)
        manager.frame([], DT)
        self.assertIn("Ação inválida", view.error)
        manager.frame([key(pg.K_RETURN)], 1)
        self.assertEqual(ep.env.snapshot(), initial)
        record.assert_not_called()
        manager.frame([key(pg.K_r)], 0)
        record.assert_called_once()
        self.assertIsNone(view.error)
        manager.frame([key(pg.K_RETURN)], 0)
        manager.frame([], DT)
        self.assertEqual(ep.env.result.steps, 1)

    def test_cancel_click_and_ignore_held_navigation(self):
        track = Circuit.load("circuits/C1.json")
        ep = Episode(Environment(track), None)
        view = View(self.canvas, track, True, menu=True)
        keys = {pg.K_RIGHT: True, pg.K_LEFT: False, pg.K_SPACE: False}
        with patch("pygame.key.get_pressed", return_value=keys):
            manager = ScreenManager(RaceScreen(ep, view, None, menu=self.menu))
            manager.frame([], 0)
            down, up = click(view.buttons[pg.K_RETURN])
            manager.frame([down, pg.event.Event(pg.WINDOWFOCUSLOST), up], DT)
            manager.frame([], DT)
            self.assertEqual(ep.env.result.steps, 0)
            manager.frame([key(pg.K_KP_ENTER)], 0)
            manager.frame([], DT)
            self.assertEqual(ep.last_action, Action.STRAIGHT)
            manager.frame([pg.event.Event(pg.KEYUP, key=pg.K_RIGHT)], DT)
            self.assertEqual(ep.last_action, Action.RIGHT)

    def test_multiple_menu_sessions_collect_once(self):
        enter = [key(pg.K_RETURN), pg.event.Event(pg.KEYUP, key=pg.K_RETURN)]
        frames = [enter, enter, enter, [key(pg.K_p)], [key(pg.K_m)],
                  enter, enter, [key(pg.K_m)], [pg.event.Event(pg.QUIT)]]
        with patch("pygame.event.get", side_effect=frames), \
             patch("autonomous_racing.__main__.describe") as report:
            menu_session({"simple": Mock()})
        self.assertEqual(report.call_count, 2)
        for call in report.call_args_list:
            name, rows = call.args
            self.assertEqual(name, "manual")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].termination_reason, "interrupted")
