"""Session-local resources. Call after set_mode and font.init."""
from pathlib import Path
from typing import Callable

import pygame as pg


ROOT = Path(__file__).resolve().parents[1] / "assets"


class Assets:
    """Shared surfaces and fonts are read-only to callers."""

    def __init__(self, root: Path = ROOT):
        self.root = root.resolve()
        self.issues: dict[str, str] = {}
        self._images = {}
        self._scaled = {}
        self._fonts = {}

    def image(self, name: str, bounds: tuple[int, int] | None = None, *,
              pixel_art: bool = False,
              fallback: Callable[[], pg.Surface] | None = None) -> pg.Surface:
        """Fit within bounds. A fallback factory draws an optional resource once."""
        if name in self._images and name in self.issues and fallback is None:
            raise OSError(f"{name}: {self.issues[name]}")
        if name not in self._images:
            path = (self.root / name).resolve()
            if not path.is_relative_to(self.root):
                raise ValueError(f"Recurso fora do pacote: {name}")
            if pg.display.get_surface() is None:
                raise RuntimeError("Inicialize a janela antes de carregar imagens.")
            try:
                raw = pg.image.load(str(path))
                alpha = raw.get_masks()[3] or raw.get_colorkey() is not None
                self._images[name] = raw.convert_alpha() if alpha else raw.convert()
            except (OSError, pg.error) as exc:
                self.issues[name] = str(exc)
                if fallback is None:
                    raise
                self._images[name] = fallback()

        source = self._images[name]
        if bounds is None:
            return source
        width, height = bounds
        if width <= 0 or height <= 0:
            raise ValueError("A área da imagem precisa ser positiva.")
        ratio = min(width / source.get_width(), height / source.get_height())
        size = tuple(max(1, round(n * ratio)) for n in source.get_size())
        if size == source.get_size():
            return source
        key = (name, size, pixel_art)
        if key not in self._scaled:
            scale = pg.transform.scale if pixel_art else pg.transform.smoothscale
            self._scaled[key] = scale(source, size)
        return self._scaled[key]

    def font(self, size: int, *, bold=False) -> pg.font.Font:
        key = (size, bold)
        if key not in self._fonts:
            name = "fonts/ui_bold.ttf" if bold else "fonts/ui_regular.ttf"
            if name not in self.issues:
                try:
                    font = pg.font.Font(str(self.root / name), size)
                except (OSError, pg.error) as exc:
                    self.issues[name] = str(exc)
            if name in self.issues:
                font = pg.font.Font(None, size)
                font.set_bold(bold)
            self._fonts[key] = font
        return self._fonts[key]
