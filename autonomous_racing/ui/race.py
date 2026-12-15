"""Static race artwork and local sensor overlays. Geometry is read only."""
from cmath import rect

import pygame as pg

from ..circuit import RADIUS
from .. import sensors
from . import components, theme

SCALE = 1.5
SPRITE_SCALE = 3
FIELD = (1020, 660)
PANEL = pg.Rect(204, 189, 612, 301)
CARS = {"C1": "fusca_red", "C2": "gol_blue", "C3": "opala_yellow",
        "C3-mirror": "opala_yellow", "C4": "fusca_red"}


def fit_scale(track):
    """Fit positive world coordinates while preserving the original maximum zoom."""
    margin = track.width + 8
    return min(SCALE, FIELD[0]/(max(p.real for p in track.points)+margin),
               FIELD[1]/(max(p.imag for p in track.points)+margin))


def xy(p, scale=SCALE):
    return round(p.real*scale), round(p.imag*scale)


def box_rect(box, scale=SCALE):
    left, top = xy(box.low, scale)
    right, bottom = xy(box.high, scale)
    return pg.Rect(left, top, right-left, bottom-top)


def _tile(surface, assets, name, color):
    try:
        tile = assets.image(f"race/{name}.png")
    except (OSError, pg.error):
        surface.fill(color)
        return
    for y in range(0, surface.get_height(), tile.get_height()):
        for x in range(0, surface.get_width(), tile.get_width()):
            surface.blit(tile, (x, y))


def _road(surface, track, extra, color, scale):
    radius = track.width + extra
    for a, b in track.edges:
        normal = (b-a)*1j/abs(b-a)*radius
        pg.draw.polygon(surface, color, [xy(a-normal, scale), xy(b-normal, scale), xy(b+normal, scale), xy(a+normal, scale)])
        pg.draw.circle(surface, color, xy(a, scale), round(radius*scale))


def _decorate(surface, track, assets, scale):
    # Fixed visual placement without consuming the experiment's random stream.
    positions = {
        "bush": [(22, 22), (48, 29), (996, 26), (977, 47), (23, 634),
                 (53, 641), (995, 634), (174, 248), (849, 416)],
        "tires": [(34, 55), (967, 625), (940, 639), (850, 240), (169, 426)],
        "flowers": [(75, 18), (949, 19), (994, 597), (21, 591),
                    (172, 280), (851, 387), (134, 144), (887, 519)],
    }
    for name, centers in positions.items():
        try:
            image = assets.image(f"race/{name}.png", (32, 32), pixel_art=True)
        except (OSError, pg.error):
            continue
        for center in centers:
            if track.distance(complex(*center)/scale) > track.width + 7 + 23/scale:
                surface.blit(image, image.get_rect(center=center))


def track_surface(track, assets):
    scale = fit_scale(track)
    base = pg.Surface(FIELD)
    _tile(base, assets, "grass", theme.GRASS)
    _decorate(base, track, assets, scale)
    _road(base, track, 6, theme.NAVY, scale)
    _road(base, track, 4, "#DBE4DD", scale)
    # Cut the texture with a drawing-only stencil, independent of sensor queries.
    road = pg.Surface(FIELD)
    _tile(road, assets, "asphalt", theme.SLATE)
    stencil = pg.Surface(FIELD)
    _road(stencil, track, 0, "white", scale)
    road.blit(stencil, (0, 0), special_flags=pg.BLEND_RGB_MULT)
    road.set_colorkey("black")
    base.blit(road, (0, 0))

    for a, b in track.visible_edges():
        offset = (b-a)*1j/abs(b-a)*track.ink/2
        pg.draw.polygon(base, theme.WHITE, [xy(a-offset, scale), xy(b-offset, scale), xy(b+offset, scale), xy(a+offset, scale)])
    for gate in track.gates[:-1]:
        pg.draw.line(base, "#86AFBA", xy(gate.a, scale), xy(gate.b, scale), 2)
    forward = track.gates[-1].forward
    side = 1j*forward
    rows = max(2, round(2*track.width*scale/9))
    size = 2*track.width/rows
    for row in range(rows):
        for col in (-1, 0):
            start = track.start + (row*size-track.width)*side + col*size*forward
            corners = [xy(start+size*d, scale) for d in (0, side, side+forward, forward)]
            pg.draw.polygon(base, theme.WHITE if (row+col)%2 else theme.NAVY, corners)
    for box in track.obstacles:
        area = box_rect(box, scale)
        try:
            # Rounding opposite corners can give a square a one-pixel aspect difference.
            crate = pg.transform.scale(assets.image("race/crate.png"), area.size)
        except (OSError, pg.error):
            crate = None
        if crate and crate.get_size() == area.size:
            base.blit(crate, area)
        else:
            pg.draw.rect(base, "#FFB750", area)
            pg.draw.rect(base, theme.NAVY, area, 2)
            pg.draw.line(base, "#82481E", area.topleft, (area.right-1, area.bottom-1), 2)
            pg.draw.line(base, "#82481E", (area.right-1, area.top), (area.left, area.bottom-1), 2)
    return base


def vehicle(assets, circuit):
    diameter = round(2*RADIUS*SCALE)*SPRITE_SCALE
    name = CARS.get(circuit, "fusca_red")
    try:
        return assets.image(f"race/{name}.png", (diameter, diameter))
    except (OSError, pg.error):
        image = pg.Surface((diameter, diameter), pg.SRCALPHA)
        pg.draw.polygon(image, theme.ORANGE, [(2, 3), (diameter-1, diameter//2), (2, diameter-3)])
        return image


def draw_vehicle(screen, state, car, show, scale=SCALE):
    center = xy(state.center, scale)
    hits = []
    if show:
        for angle, hit in zip(sensors.ANGLES, state.result.observation.distances):
            end = xy(state.center + rect(sensors.RANGE if hit is None else hit, state.heading+angle), scale)
            color = theme.CYAN if hit is None else theme.GOLD
            pg.draw.line(screen, theme.NAVY, center, end, 3)
            pg.draw.line(screen, color, center, end, 1)
            if hit is not None:
                hits.append(end)
    components.sprite(screen, car, center, state.heading)
    if show:
        pg.draw.circle(screen, "#DFA7FF", center, round(RADIUS*scale), 1)
        for end in hits:
            pg.draw.circle(screen, theme.NAVY, end, 5)
            pg.draw.circle(screen, theme.GOLD, end, 3)
        radius = 2 if scale >= 1.4 else 1
        for point, bit in zip(state.sensors, state.result.observation.line):
            pg.draw.circle(screen, theme.NAVY, xy(point, scale), radius+1)
            if bit or radius == 2:
                pg.draw.circle(screen, theme.LIME, xy(point, scale), radius, 0 if bit else 1)
            else:
                pg.draw.circle(screen, theme.LIME, xy(point, scale), 2, 1)
