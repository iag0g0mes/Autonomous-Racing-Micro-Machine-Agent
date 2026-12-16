"""Static scenery in field pixels. No simulation coordinates or random draws."""
import pygame as pg

from . import theme

SURFACES = {
    "C1": ("oak", "#AE7B53"),
    "C2": ("cloth", "#AE6656"),
    "C3": ("felt", "#22675A"),
    "C3-mirror": ("felt", "#22675A"),
    "C4": ("rug", "#4F698B"),
    "C5": ("walnut", "#84553E"),
}


def surface_for(name):
    return SURFACES.get(name, ("grass", theme.GRASS))


# Sprite, center, longest side before rotation, counterclockwise degrees.
LAYOUTS = {
    "C1": (
        ("notebook", (15, 3), 116, -16),
        ("pencil", (392, 163), 110, 7),
        ("eraser", (477, 161), 41, -14),
        ("mug", (849, 280), 60, -64),
        ("pencil", (985, 651), 107, 36),
        ("eraser", (30, 629), 42, 23),
    ),
    "C2": (
        ("toast", (179, 140), 76, -13),
        ("egg", (867, 242), 78, 17),
        ("cookie", (155, 423), 45, 21),
        ("spoon", (572, 535), 108, -7),
        ("mug", (1004, 9), 86, 155),
        ("cookie", (43, 643), 49, 0),
    ),
    "C4": (
        ("puzzle", (28, 23), 73, 18),
        ("brick", (302, 161), 36, -9),
        ("brick", (348, 161), 35, 6),
        ("die", (849, 377), 41, 16),
        ("domino", (171, 256), 63, -7),
        ("puzzle", (971, 647), 69, -29),
        ("die", (34, 631), 42, -20),
    ),
    "C5": (
        ("mug", (314, 125), 90, 20),
        ("cookie", (225, 123), 52, -6),
        ("spoon", (710, 137), 106, 13),
        ("toast", (851, 429), 57, 7),
        ("cookie", (18, 281), 52, 11),
        ("cookie", (998, 647), 47, -16),
    ),
}

_POOL = (
    ("red", (38, 33), 50, -18),
    ("yellow", (90, 18), 48, 15),
    ("eight", (848, 320), 52, 12),
    ("chalk", (178, 250), 37, -18),
    ("yellow", (954, 598), 51, -30),
    ("red", (993, 638), 51, 7),
)
LAYOUTS["C3"] = _POOL
LAYOUTS["C3-mirror"] = tuple(
    (sprite, (x, 660-y), size, -angle) for sprite, (x, y), size, angle in _POOL
)


def decorate(surface, assets, name):
    for sprite, center, size, angle in LAYOUTS.get(name, ()):
        try:
            source = assets.image(f"race/environments/{sprite}.png", (size, size),
                                  pixel_art=True)
        except (OSError, pg.error):
            continue
        image = pg.transform.rotate(source, angle)
        bounds = image.get_rect(center=center)
        shadow = image.copy()
        shadow.fill((29, 20, 32, 80), special_flags=pg.BLEND_RGBA_MULT)
        surface.blit(shadow, bounds.move(2, 3))
        surface.blit(image, bounds)
