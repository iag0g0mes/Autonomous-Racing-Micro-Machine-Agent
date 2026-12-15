"""Drawing primitives in logical screen coordinates."""
from math import degrees

import pygame as pg

from .. import GAME_EDITION, GAME_TITLE
from . import theme


def panel(target, rect, color=theme.NAVY, radius=0):
    return pg.draw.rect(target, color, rect, border_radius=radius)


def label(target, font, text, center, color=theme.WHITE):
    image = font.render(text, True, color)
    return target.blit(image, image.get_rect(center=center))


def sprite(target, source, center, heading=0.0):
    """A right-facing original uses clockwise simulation radians."""
    image = pg.transform.rotate(source, -degrees(heading)) if heading else source
    return target.blit(image, image.get_rect(center=center))


def header(assets):
    """Compact banner shared by selection and reading screens."""
    bar = pg.Surface((theme.SIZE[0], 100))
    bar.fill(theme.NAVY)
    try:
        banner = assets.image("promo/banner_scene.png", theme.SIZE)
        bar.blit(banner, banner.get_rect(center=(510, 0)))
        bar.fill("#42567A", special_flags=pg.BLEND_RGB_MULT)
    except (OSError, pg.error):
        pass
    try:
        mark = assets.image("brand/wordmark.png", (390, 78))
        bar.blit(mark, mark.get_rect(center=(218, 49)))
    except (OSError, pg.error):
        label(bar, assets.font(36), GAME_TITLE, (218, 34))
        label(bar, assets.font(24), GAME_EDITION, (218, 68), theme.GOLD)
    pg.draw.line(bar, theme.GOLD, (0, 97), (1019, 97), 3)
    return bar


def button(target, area, *, active=False, focus=False, pressed=False, enabled=True):
    """Use the same focus ring and pressed state across secondary screens."""
    if focus:
        pg.draw.rect(target, theme.WHITE, area.inflate(8, 8), 2, border_radius=10)
    color = theme.GOLD if active else theme.COBALT
    if not enabled:
        color = "#354864"
    elif pressed:
        color = theme.CYAN
    panel(target, area, color, radius=8)
    return theme.NAVY if color in (theme.GOLD, theme.CYAN) else theme.WHITE
