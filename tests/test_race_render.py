from cmath import rect
from dataclasses import replace
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame as pg

from autonomous_racing.__main__ import Episode, Environment, Circuit, SimpleAgent
from autonomous_racing.contracts import Action
from autonomous_racing.environment import DT
from autonomous_racing.geometry import Box
from autonomous_racing.render import RaceScreen, View, SIZE
from autonomous_racing.ui.assets import Assets
from autonomous_racing import sensors
from autonomous_racing.ui import environments, race, theme
from autonomous_racing.ui.race import box_rect, draw_vehicle, xy
from autonomous_racing.ui.screens import ScreenManager


class RaceRenderTests(unittest.TestCase):
    def setUp(self):
        pg.display.init()
        pg.font.init()
        self.addCleanup(pg.quit)
        self.screen = pg.display.set_mode(SIZE)
        self.track = Circuit.load("circuits/C4.json")
        self.episode = Episode(Environment(self.track), SimpleAgent())

    def test_scenery_clearance_and_repeatability(self):
        assets = Assets()
        for name in race.CARS:
            with self.subTest(circuit=name):
                track = Circuit.load(f"circuits/{name}.json")
                self.assertIn(name, environments.SURFACES)
                protected = pg.Surface(race.FIELD, pg.SRCALPHA)
                race._road(protected, track, 7, "white", race.fit_scale(track))
                protected.fill("white", race.PANEL)
                scenery = pg.Surface(race.FIELD, pg.SRCALPHA)
                environments.decorate(scenery, assets, name)
                pixels = pg.mask.from_surface(scenery, 0)
                self.assertGreater(pixels.count(), 0)
                self.assertIsNone(pixels.overlap(pg.mask.from_surface(protected), (0, 0)))
                first = race.track_surface(track, assets)
                self.assertEqual(first.get_size(), race.FIELD)
                second = race.track_surface(track, assets)
                self.assertEqual(pg.image.tobytes(first, "RGB"), pg.image.tobytes(second, "RGB"))
        self.assertFalse(assets.issues)

    def test_ray_pixels_match_observation(self):
        # Draw on a separate canvas, independently of the HUD.
        car = pg.Surface((1, 1), pg.SRCALPHA)
        state = self.episode.env.snapshot()
        self.track.obstacles = (Box(447+192j, 463+208j),)
        for x, hit in ((340, None), (357, 90), (387, 60)):
            center = complex(x, 200)
            obs = sensors.observe(self.track, center, 0)
            self.assertEqual(obs.distances, (None, hit, None))
            pose = replace(state, center=center, sensors=sensors.points(center, 0),
                           result=replace(state.result, observation=obs))
            for scale in (1.5, 0.88):
                self.screen.fill("black")
                draw_vehicle(self.screen, pose, car, True, scale)
                for angle, reading in zip(sensors.ANGLES, obs.distances):
                    length = sensors.RANGE if reading is None else reading
                    end = xy(center+rect(length, angle), scale)
                    color = theme.CYAN if reading is None else theme.GOLD
                    self.assertEqual(self.screen.get_at(end), pg.Color(color))
                    beyond = xy(center+rect(length+10, angle), scale)
                    self.assertEqual(self.screen.get_at(beyond), pg.Color("black"))

    def test_skins_and_obstacle_bounds(self):
        assets = Assets()
        for name, skin in (("C1", "fusca_red"), ("C2", "gol_blue"), ("C3", "opala_yellow"),
                           ("C3-mirror", "opala_yellow"), ("C4", "fusca_red")):
            track = Circuit.load(f"circuits/{name}.json")
            view = View(self.screen, track, False, assets=assets)
            self.assertIs(view.car, assets.image(f"race/{skin}.png", (54, 54)))
            self.assertEqual(view.car.get_size(), (54, 54))
            for box in track.obstacles:
                area = box_rect(box, view.scale)
                self.assertEqual(area.topleft, xy(box.low, view.scale))
                self.assertEqual(area.bottomright, xy(box.high, view.scale))
                expected = pg.transform.scale(assets.image("race/crate.png"), area.size)
                self.assertEqual(pg.image.tobytes(view.base.subsurface(area), "RGB"),
                                 pg.image.tobytes(expected, "RGB"))
        self.assertFalse(any(key.startswith("race/") for key in assets.issues))

    def test_missing_images_and_sensor_toggle(self):
        with TemporaryDirectory() as root:
            view = View(self.screen, self.track, False, assets=Assets(Path(root)))
            state = self.episode.env.snapshot()
            point = xy(state.sensors[2])
            view.draw(state, "PAUSA", True)
            lit = self.screen.get_at(point)
            view.draw(state, "PAUSA", False)
            self.assertNotEqual(lit, self.screen.get_at(point))
            self.assertEqual(state, self.episode.env.snapshot())

    def test_buttons_and_return(self):
        menu, record, finish = Mock(), Mock(), Mock()
        view = View(self.screen, self.track, False, menu=True)
        race = RaceScreen(self.episode, view, record, menu=menu, on_finish=finish)
        screens = ScreenManager(race)
        screens.frame([], 0)

        def click(key, release=None):
            events = [pg.event.Event(kind, button=1, pos=view.buttons[target].center)
                      for kind, target in ((pg.MOUSEBUTTONDOWN, key), (pg.MOUSEBUTTONUP, release or key))]
            screens.frame(events, 0)

        click(pg.K_RETURN, pg.K_r)
        record.assert_not_called()
        click(pg.K_RETURN)
        screens.frame([], DT)
        self.assertEqual(view.last_action, Action.STRAIGHT)
        click(pg.K_p)
        click(pg.K_s)
        screens.frame([], 2)
        self.assertFalse(race.show)
        self.assertEqual(self.episode.env.result.steps, 1)
        click(pg.K_p)
        screens.frame([], DT)
        self.assertEqual(self.episode.env.result.steps, 2)
        click(pg.K_r)
        record.assert_called_once()
        self.assertIsNone(view.last_action)
        self.assertEqual(self.episode.env.result.steps, 0)
        click(pg.K_m)
        finish.assert_called_once()
        self.assertEqual(self.episode.env.result.termination_reason, "interrupted")
        menu.draw.assert_called_once()
