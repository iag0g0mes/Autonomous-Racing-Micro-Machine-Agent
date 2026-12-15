import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame as pg

from autonomous_racing.__main__ import menu_session
from autonomous_racing.agents.simple import SimpleAgent
from autonomous_racing.circuit import Circuit
from autonomous_racing.ui.menu import MainMenu
from autonomous_racing.ui.screens import ScreenManager
from autonomous_racing.ui.selector import CIRCUITS, CircuitSelector, preview
from autonomous_racing.ui.theme import SIZE


def press(key):
    return [pg.event.Event(kind, key=key) for kind in (pg.KEYDOWN, pg.KEYUP)]


def click(rect):
    return [pg.event.Event(kind, pos=rect.center, button=1)
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)]


class SelectorTests(unittest.TestCase):
    def setUp(self):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        self.screen = pg.display.set_mode(SIZE)
        self.start = Mock(return_value=Mock())
        self.menu = MainMenu(self.screen, ("simple", "reflex", "model"), start=self.start)

    def test_public_catalogue_and_modes(self):
        public = MainMenu(self.screen, ("simple",), start=self.start)
        selector = CircuitSelector(public, "simple", self.start)
        self.assertEqual(selector.names, ["C1", "C2", "C3", "C3-mirror", "C4"])
        self.assertEqual(selector.mode, "simple")
        self.assertNotIn("policy", selector.groups)
        self.assertEqual(selector.name, "C1")

    def test_geometry(self):
        images = {}
        for name in ("C1", "C2", "C3", "C3-mirror", "C4"):
            track = Circuit.load(CIRCUITS / (name + ".json"))
            with patch.object(track, "visible_edges", wraps=track.visible_edges) as ink:
                image = preview(track)
                ink.assert_called_once()
            self.assertEqual(image.get_size(), (408, 264))
            images[name] = pg.image.tobytes(image, "RGB")
        self.assertEqual(len(set(images.values())), 5)

    def test_keyboard_return_preserves_selection(self):
        screens = ScreenManager(self.menu)
        screens.frame(press(pg.K_DOWN) + press(pg.K_RETURN), 0)
        screens.frame(press(pg.K_UP) + press(pg.K_TAB) + press(pg.K_RETURN), 1)
        self.assertEqual(self.menu.selection.policy, "simple")
        self.assertEqual(self.menu.selection.circuit, "C4")
        screens.frame(press(pg.K_ESCAPE), 0)
        self.assertEqual(self.menu.focus, 1)
        self.start.assert_not_called()
        screens.frame(press(pg.K_RETURN), 0)
        down, up = press(pg.K_RETURN)
        screens.frame([down, down], 1)
        self.start.assert_not_called()
        screens.frame([up], 1)
        self.start.assert_called_once_with(CIRCUITS / "C4.json", "simple")
        self.start.return_value.update.assert_called_once_with(0)

    def test_mouse_and_back(self):
        selector = CircuitSelector(self.menu, "model", self.start)
        screens = ScreenManager(self.menu)
        screens.push(selector)
        screens.frame(click(selector.rects["C3-mirror"]), 0)
        screens.frame([click(selector.rects["start"])[0], click(selector.rects["back"])[1]], 0)
        self.start.assert_not_called()
        screens.frame(click(selector.rects["back"]), 0)
        screens.frame(click(self.menu.rects[2]), 0)
        screens.frame(click(selector.rects["start"]), 0)
        self.start.assert_called_once_with(CIRCUITS / "C3-mirror.json", "model")

    def test_missing_invalid_and_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            empty = CircuitSelector(self.menu, "manual", self.start, folder)
            ScreenManager(empty).frame(press(pg.K_RETURN), 0)
            self.assertFalse(empty.names)
            (folder / "C1.json").write_text("{}", encoding="utf8")
            (folder / "C2.json").write_bytes((CIRCUITS / "C2.json").read_bytes())
            selector = CircuitSelector(self.menu, "manual", self.start, folder)
            manager = ScreenManager(selector)
            manager.frame(press(pg.K_RETURN), 0)
            self.start.assert_not_called()
            self.assertIn("C1.json", selector.error)
            manager.frame(press(pg.K_DOWN), 0)
            self.assertFalse(selector.error)
            self.start.side_effect = ValueError("Largada inválida")
            manager.frame(press(pg.K_RETURN), 0)
            self.assertIn("C2.json", selector.error)
            self.assertIsNone(selector.track)

    def test_episode_only_after_confirmation(self):
        agent = Mock(wraps=SimpleAgent())
        factory = Mock(return_value=agent)

        def events():
            yield press(pg.K_DOWN) + press(pg.K_RETURN)
            yield press(pg.K_DOWN)
            factory.assert_not_called()
            yield press(pg.K_RETURN)
            factory.assert_called_once_with()
            agent.reset.assert_called_once()
            agent.act.assert_not_called()
            yield press(pg.K_r)
            yield press(pg.K_ESCAPE)

        with patch("pygame.event.get", side_effect=events()), \
             patch("autonomous_racing.__main__.describe") as summary:
            menu_session({"simple": factory})
        rows = summary.call_args.args[1]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r.agent == "simple" and r.scenario.startswith("C2@") for r in rows))
        agent.act.assert_not_called()

    def test_menu_lap_matches_direct_episode(self):
        from autonomous_racing.__main__ import conditions, prepare_episode
        from autonomous_racing.environment import Config

        config = Config()
        agents = {"simple": SimpleAgent}
        scenario, track = next(conditions(CIRCUITS / "C1.json", [0.0], 1, None, config.max_steps))
        expected = []
        episode, record = prepare_episode(agents, "simple", track, config, None, scenario, expected)
        while not episode.env.result.done:
            episode.advance()
        record()

        def events():
            yield press(pg.K_DOWN) + press(pg.K_RETURN)
            yield press(pg.K_RETURN)
            yield press(pg.K_RETURN)
            for _ in range(301):
                yield []
            yield [pg.event.Event(pg.QUIT)]

        with patch("pygame.event.get", side_effect=events()), \
             patch("pygame.time.Clock") as clock, \
             patch("autonomous_racing.__main__.describe") as summary:
            clock.return_value.tick.return_value = 100
            menu_session(agents)
        summary.assert_called_once_with("simple", expected)
