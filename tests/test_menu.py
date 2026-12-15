import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame as pg

from autonomous_racing.__main__ import main
from autonomous_racing.ui import theme
from autonomous_racing.ui.assets import Assets
from autonomous_racing.ui.guide import ABOUT, GUIDE, InfoScreen
from autonomous_racing.ui.menu import MainMenu, OPTIONS
from autonomous_racing.ui.screens import ScreenManager


def key(code, mod=0):
    return pg.event.Event(pg.KEYDOWN, key=code, mod=mod)


class MenuTests(unittest.TestCase):
    def setUp(self):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        self.screen = pg.display.set_mode(theme.SIZE)
        self.menu = MainMenu(self.screen, ("simple", "reflex", "model"))
        self.manager = ScreenManager(self.menu)

    def frame(self, *events):
        return self.manager.frame(events, 1/60)

    def test_keyboard_confirm_and_exit(self):
        self.assertEqual(self.menu.focus, 0)
        self.frame(key(pg.K_TAB, pg.KMOD_SHIFT))
        self.assertEqual(self.menu.focus, 5)
        self.frame(key(pg.K_TAB))
        for index in range(5):
            self.assertTrue(self.frame(key(pg.K_RETURN)))
            self.assertEqual(self.menu.selected, index)
            if index in (3, 4):
                self.frame(key(pg.K_ESCAPE))
                self.assertEqual(self.menu.focus, index)
            self.assertEqual(self.screen.get_at((700, self.menu.rects[index].centery)),
                             pg.Color(theme.GOLD))
            self.frame(key(pg.K_DOWN))
        self.frame(key(pg.K_UP))
        self.assertTrue(self.frame(key(pg.K_ESCAPE)))
        self.assertEqual(self.menu.focus, 5)
        self.assertFalse(self.frame(key(pg.K_RETURN)))

    def test_pointer_requires_matching_press_and_release(self):
        def mouse(kind, index):
            return pg.event.Event(kind, pos=self.menu.rects[index].center, button=1)

        self.frame(mouse(pg.MOUSEMOTION, 1))
        self.assertEqual(self.menu.focus, 1)
        self.frame(mouse(pg.MOUSEBUTTONDOWN, 1))
        self.assertEqual(self.menu.pressed, 1)
        self.frame(mouse(pg.MOUSEBUTTONUP, 2))
        self.assertIsNone(self.menu.selected)
        self.frame(mouse(pg.MOUSEBUTTONDOWN, 2), pg.event.Event(pg.WINDOWFOCUSLOST),
                   mouse(pg.MOUSEBUTTONUP, 2))
        self.assertIsNone(self.menu.selected)
        self.frame(mouse(pg.MOUSEBUTTONDOWN, 3), mouse(pg.MOUSEBUTTONUP, 3))
        self.assertEqual(self.menu.selected, 3)
        self.frame(key(pg.K_RETURN))
        self.assertFalse(self.frame(mouse(pg.MOUSEBUTTONDOWN, 5), mouse(pg.MOUSEBUTTONUP, 5)))

    def test_guide_navigation_and_cache(self):
        self.menu.start = unittest.mock.Mock(side_effect=AssertionError)
        self.menu.focus = 3
        self.menu.selection.circuit = "C3"
        with patch.object(self.manager, "push", wraps=self.manager.push) as push:
            self.frame(key(pg.K_RETURN))
            guide = push.call_args.args[0]
        self.assertIsInstance(guide, InfoScreen)
        self.assertFalse(guide.about)
        self.assertEqual(guide.page, 0)
        self.frame(key(pg.K_RIGHT))
        self.frame(key(pg.K_LEFT))
        with patch.object(pg.image, "load", side_effect=AssertionError):
            self.frame(key(pg.K_TAB, pg.KMOD_SHIFT))
            self.assertEqual(guide.page, len(GUIDE)-1)
            for i in range(len(GUIDE)):
                self.frame(key(pg.K_RIGHT))
                self.assertEqual(guide.page, i)
            self.assertEqual(len(guide.pages), len(GUIDE))
            self.frame(key(pg.K_ESCAPE))
        self.assertEqual(self.menu.focus, 3)
        self.assertEqual(self.menu.selection.circuit, "C3")
        self.frame(key(pg.K_DOWN), key(pg.K_RETURN))
        self.assertEqual(self.menu.selected, 4)
        self.assertFalse(self.frame(pg.event.Event(pg.QUIT)))
        self.menu.start.assert_not_called()

    def test_info_clicks_and_missing_assets(self):
        def down(area):
            return pg.event.Event(pg.MOUSEBUTTONDOWN, pos=area.center, button=1)

        def up(area):
            return pg.event.Event(pg.MOUSEBUTTONUP, pos=area.center, button=1)

        with tempfile.TemporaryDirectory() as root:
            assets = Assets(Path(root))
            menu = MainMenu(self.screen, ("simple",), assets)
            screens = ScreenManager(menu)
            for index in (3, 4):
                with patch.object(screens, "push", wraps=screens.push) as push:
                    area = menu.rects[index]
                    screens.frame([down(area), up(area)], 0)
                    page = push.call_args.args[0]
                self.assertEqual(page.about, index == 4)
                screens.frame([down(page.tabs[1]), up(page.tabs[2])], 0)
                self.assertEqual(page.page, 0)
                for i, tab in enumerate(page.tabs):
                    screens.frame([down(tab), up(tab)], 0)
                    self.assertEqual(page.page, i)
                if not page.about:
                    self.assertIn("guide/sensor_detail.png", assets.issues)
                else:
                    self.assertIn("promo/fusca_red.png", assets.issues)
                screens.frame([key(pg.K_TAB)], 0)
                self.assertEqual(page.page, 0)
                with patch.object(menu, "draw") as draw:
                    screens.frame([down(page.back), pg.event.Event(pg.WINDOWFOCUSLOST),
                                   up(page.back)], 0)
                    draw.assert_not_called()
                    screens.frame([down(page.back), up(page.back)], 0)
                    draw.assert_called_once()
                self.assertEqual(menu.focus, index)

    def test_info_content_fits(self):
        assets = self.menu.assets
        self.assertEqual((len(GUIDE), len(ABOUT)), (6, 5))
        for about in (False, True):
            view = InfoScreen(self.screen, assets, about=about)
            original = view._sections

            def check_sections(*args):
                bottom = original(*args)
                limit = {"Os carros": 576, "Agentes inteligentes": 340,
                         "Inspirações": args[3]+120}.get(view.names[view.page], 622)
                self.assertLessEqual(bottom, limit, args[1][0][0])
                return bottom

            with patch.object(view, "_sections", side_effect=check_sections):
                for i, tab in enumerate(view.tabs):
                    view.page = i
                    view.draw()
                    label = f"{i+1}   {view.names[i]}"
                    self.assertLessEqual(assets.font(22, bold=True).size(label)[0], tab.w-12)
            self.assertEqual(len(view.pages), len(view.tabs))
        self.assertFalse([name for name in assets.issues if name.endswith(".png")])

    def test_public_installation(self):
        menu = MainMenu(self.screen, ("simple",))
        screens = ScreenManager(menu)
        screens.frame([key(pg.K_DOWN)], 0)
        self.assertIn("Não desvia", menu._hint())
        screens.frame([key(pg.K_DOWN), key(pg.K_RETURN)], 0)
        self.assertIn("indisponível", menu._hint())
        self.assertIsNone(menu.selected)
        self.assertFalse(screens.frame([pg.event.Event(pg.QUIT)], 0))

    def test_layout_and_no_image_io_per_frame(self):
        self.assertFalse(any(name.endswith(".png") for name in self.menu.assets.issues))
        self.assertEqual(len(self.menu.rects), 6)
        with patch.object(pg.image, "load", side_effect=AssertionError):
            for i, (_, text, _) in enumerate(OPTIONS):
                self.assertLess(self.menu.font.size(text)[0], 500)
                self.assertTrue(self.screen.get_rect().contains(self.menu.rects[i]))
                self.frame(key(pg.K_DOWN))
        self.assertEqual(self.menu.rects[-1].bottom, 684)

    def test_missing_art(self):
        with tempfile.TemporaryDirectory() as root:
            menu = MainMenu(self.screen, (), Assets(Path(root)))
            menu.draw()
            self.assertIn("promo/banner_scene.png", menu.assets.issues)
            self.assertIn("brand/wordmark.png", menu.assets.issues)

    def test_menu_entry_never_builds_episode(self):
        with patch.object(sys, "argv", ["autonomous_racing", "--menu"]), \
             patch("autonomous_racing.__main__.experiment", side_effect=AssertionError), \
             patch("pygame.event.get", side_effect=[[key(pg.K_RETURN)], [pg.event.Event(pg.QUIT)]]):
            main()
        self.assertFalse(pg.display.get_init())

    def test_incompatible_options(self):
        for option in (["--headless"], ["--agent", "manual"], ["--csv", "out.csv"]):
            with patch.object(sys, "argv", ["autonomous_racing", "--menu", *option]), \
                 redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
