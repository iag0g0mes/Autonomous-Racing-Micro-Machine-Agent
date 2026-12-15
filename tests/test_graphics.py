import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame as pg

from autonomous_racing.__main__ import Episode
from autonomous_racing.agents.simple import SimpleAgent
from autonomous_racing.circuit import Circuit
from autonomous_racing.environment import DT, Environment
from autonomous_racing.render import RaceScreen
from autonomous_racing.ui import components, theme
from autonomous_racing.ui.assets import Assets
from autonomous_racing.ui.screens import ScreenManager


class Graphics(unittest.TestCase):
    def setUp(self):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        self.screen = pg.display.set_mode((320, 240))
        self.assets = Assets()

    def test_packaged_images(self):
        for icon in ("wheel", "reflex", "model", "code", "info", "exit"):
            for n in (24, 48):
                image = self.assets.image(f"menu/icons/{icon}_{n}.png")
                self.assertEqual(image.get_size(), (n, n))
                self.assertEqual(image.get_at((0, 0)).a, 0)
        for name in ("fusca_red", "gol_blue", "opala_yellow"):
            car = self.assets.image(f"race/{name}.png")
            self.assertEqual(car.get_size(), (540, 540))
            self.assertEqual(car.get_at((0, 0)).a, 0)
        guide = self.assets.image("guide/sensor_detail.png")
        self.assertEqual(guide.get_size(), (880, 880))
        self.assertFalse(guide.get_flags() & pg.SRCALPHA)
        self.assertFalse(self.assets.issues)

    def test_cache_and_scaling(self):
        name = "menu/icons/wheel_24.png"
        with patch.object(pg.image, "load", wraps=pg.image.load) as load:
            original = self.assets.image(name)
            pixel = self.assets.image(name, (96, 48), pixel_art=True)
            self.assertEqual(pixel.get_size(), (48, 48))
            self.assertIs(pixel, self.assets.image(name, (48, 96), pixel_art=True))
            self.assertEqual(pixel.get_at((12, 14)), original.get_at((6, 7)))
            self.assertIsNot(pixel, self.assets.image(name, (48, 48)))
            self.assertEqual(load.call_count, 1)
        with self.assertRaises(ValueError):
            self.assets.image(name, (0, 32))
        with self.assertRaises(ValueError):
            self.assets.image("../render.py")

    def test_missing_and_broken_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            assets = Assets(Path(tmp))
            placeholder = Mock(return_value=pg.Surface((8, 4)))
            for _ in range(2):
                self.assertEqual(assets.image("optional.png", (20, 20),
                                              fallback=placeholder).get_size(), (20, 10))
            placeholder.assert_called_once_with()
            self.assertIn("optional.png", assets.issues)
            with self.assertRaises(OSError):
                assets.image("optional.png")
            with self.assertRaises(FileNotFoundError):
                assets.image("required.png")
            Path(tmp, "broken.png").write_bytes(b"invalid")
            with self.assertRaises(pg.error):
                assets.image("broken.png")
            self.assertIn("broken.png", assets.issues)
            regular = assets.font(24)
            self.assertIs(regular, assets.font(24))
            self.assertTrue(assets.font(24, bold=True).get_bold())
            self.assertFalse(regular.get_bold())
            self.assertIn("fonts/ui_regular.ttf", assets.issues)
            self.assertIn("fonts/ui_bold.ttf", assets.issues)

    def test_installed_font_is_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            fonts = Path(tmp, "fonts")
            fonts.mkdir()
            source = Path(pg.__file__).parent / pg.font.get_default_font()
            (fonts / "ui_regular.ttf").write_bytes(source.read_bytes())
            assets = Assets(Path(tmp))
            self.assertIs(assets.font(24), assets.font(24))
            self.assertFalse(assets.issues)

    def test_components_and_clockwise_rotation(self):
        center = (160, 120)
        panel = components.panel(self.screen, (10, 10, 300, 220))
        self.assertEqual(self.screen.get_at(center), pg.Color(theme.NAVY))
        rect = components.label(self.screen, self.assets.font(24), "Simulação", center)
        self.assertTrue(panel.contains(rect))
        self.assertEqual(rect.center, center)
        arrow = pg.Surface((9, 5), pg.SRCALPHA)
        arrow.set_at((8, 2), theme.GOLD)
        for i, tip in enumerate(((164, 120), (160, 124), (156, 120), (160, 116))):
            self.screen.fill(theme.NAVY)
            rect = components.sprite(self.screen, arrow, center, i*math.pi/2)
            self.assertEqual(rect.center, center)
            self.assertEqual(self.screen.get_at(tip), pg.Color(theme.GOLD))

    def test_single_dispatch_and_return(self):
        root, child = Mock(), Mock()
        manager = ScreenManager(root)
        root.handle.side_effect = lambda event, screens: screens.push(child)
        child.handle.side_effect = lambda event, screens: screens.pop()
        self.assertTrue(manager.frame([1], 0.5))
        root.update.assert_not_called()
        child.handle.assert_not_called()
        child.update.assert_called_once_with(0)
        child.draw.assert_called_once_with()
        manager.frame([], 0.125)
        child.update.assert_called_with(0.125)
        self.assertTrue(manager.frame([2], 0.5))
        root.handle.assert_called_once_with(1, manager)
        root.update.assert_called_once_with(0)
        root.handle.side_effect = child.handle.side_effect
        self.assertFalse(manager.frame([3, 4], 0.5))
        root.draw.assert_called_once_with()

    def test_pause_discards_elapsed_time(self):
        episode = Episode(Environment(Circuit.load("circuits/C1.json")), SimpleAgent())
        view = Mock()
        screens = ScreenManager(RaceScreen(episode, view, None))

        def press(key):
            screens.frame([pg.event.Event(pg.KEYDOWN, key=key)], 1.0)

        screens.frame([], 1.0)
        press(pg.K_RETURN)
        self.assertEqual(episode.env.result.steps, 0)
        screens.frame([], DT)
        self.assertEqual(episode.env.result.steps, 1)
        press(pg.K_p)
        paused = episode.env.snapshot()
        press(pg.K_s)
        view.draw.assert_called_with(paused, "PAUSA", False)
        press(pg.K_p)
        self.assertEqual(episode.env.snapshot(), paused)
        screens.frame([], DT)
        self.assertEqual(episode.env.result.steps, 2)
