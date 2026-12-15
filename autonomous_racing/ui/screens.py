"""Only the current screen receives events and time."""
from __future__ import annotations

from typing import Protocol

import pygame as pg

from .theme import NAVY, SIZE


class Screen(Protocol):
    def handle(self, event: pg.event.Event, screens: ScreenManager) -> None: ...
    def update(self, elapsed: float) -> None: ...
    def draw(self) -> None: ...


class ScreenManager:
    def __init__(self, initial: Screen):
        self._stack = [initial]

    def push(self, screen: Screen):
        self._stack.append(screen)

    def pop(self):
        self._stack.pop()

    def frame(self, events, elapsed: float) -> bool:
        """Popping the root closes the session. Never replay transition events."""
        for event in events:
            previous = self._stack[-1]
            previous.handle(event, self)
            if not self._stack:
                return False
            if self._stack[-1] is not previous:
                elapsed = 0
        current = self._stack[-1]
        current.update(elapsed)
        current.draw()
        return True

    def close(self):
        self._stack.clear()

    def replace_root(self, screen: Screen):
        self._stack[:] = [screen]


def viewport(size):
    """Fit the logical canvas without stretching either axis."""
    area = pg.Rect((0, 0), SIZE).fit(pg.Rect((0, 0), size))
    area.size = max(1, area.w), max(1, area.h)
    return area


def logical_event(event, area):
    if event.type not in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
        return event
    pos = (-1, -1)
    if area.collidepoint(event.pos):
        x, y = event.pos
        pos = ((x-area.x)*SIZE[0]//area.w, (y-area.y)*SIZE[1]//area.h)
    return pg.event.Event(event.type, {**event.dict, "pos": pos})


def run_window(caption, initial):
    """Present a fixed canvas in a resizable window for both entry points."""
    pg.display.init()
    pg.font.init()
    try:
        pg.display.set_caption(caption)
        desktop = pg.display.get_desktop_sizes()[0]
        bounds = (min(SIZE[0], desktop[0]), min(SIZE[1], desktop[1]))
        window = pg.display.set_mode(viewport(bounds).size, pg.RESIZABLE)
        canvas = pg.Surface(SIZE)
        screens = ScreenManager(initial(canvas))
        clock = pg.time.Clock()
        scaled = None
        while True:
            elapsed = clock.tick(120)/1000
            events = pg.event.get()
            area = viewport(window.get_size())
            if not screens.frame((logical_event(e, area) for e in events), elapsed):
                break
            if area.size == SIZE:
                frame = canvas
            else:
                if scaled is None or scaled.get_size() != area.size:
                    scaled = pg.Surface(area.size, depth=canvas)
                frame = pg.transform.smoothscale(canvas, area.size, scaled)
            if area.size != window.get_size():
                window.fill(NAVY)
            window.blit(frame, area)
            pg.display.flip()
    finally:
        pg.quit()
