"""Main menu. No circuit, agent or episode is constructed here."""
import pygame as pg

from .. import GAME_EDITION, GAME_NAME, GAME_TITLE
from . import components, theme
from .assets import Assets
from .guide import InfoScreen
from .screens import run_window
from .selector import CircuitSelector, Selection
from .theme import COBALT, GOLD, NAVY, SIZE, WHITE


OPTIONS = (
    ("wheel", "Jogo manual", "Dirija com as setas e acompanhe os sensores."),
    ("reflex", "Agente reativo simples", "Decisões pela leitura atual · simple ou reflex."),
    ("model", "Agente reativo baseado em modelo", "Observe como o histórico orienta o agente model."),
    ("code", "Desenvolva seu agente", "Conheça as entradas e os comandos do veículo."),
    ("info", "Sobre o simulador", "Entenda a atividade e a prova individual."),
    ("exit", "Sair", "Fechar o simulador."),
)


def _background(assets):
    base = pg.Surface(SIZE)
    base.fill(NAVY)
    # A subdued track sweeping out from behind the starting grid.
    for side in (0, 1):
        def point(x, y):
            return (SIZE[0] - x if side else x, y)

        for offset, color in ((0, "#102850"), (22, "#153665"), (27, "#102850"),
                              (95, "#0D2142")):
            pg.draw.polygon(base, color, [point(0, 360), point(270-offset, 360),
                                          point(-offset, 686), point(0, 686)])
        for row in range(6):
            for col in range(7):
                if (row + col) % 2 == 0:
                    x, y = col*22 - row*6, 565 + row*20
                    pg.draw.polygon(base, "#142B50", [point(x, y), point(x+22, y),
                                                      point(x+16, y+20), point(x-6, y+20)])
    try:
        scene = assets.image("promo/banner_scene.png", (1020, 720))
        area = pg.Rect(0, 0, 1020, 360)
        base.set_clip(area)
        base.blit(scene, scene.get_rect(center=area.center))
        base.set_clip(None)
    except (OSError, pg.error):
        pass  # Assets.issues retains the missing file for the session.
    try:
        logo = assets.image("brand/wordmark.png", (650, 130))
        base.blit(logo, logo.get_rect(center=(510, 83)))
    except (OSError, pg.error):
        components.panel(base, (170, 18, 680, 130))
        components.label(base, assets.font(52, bold=True), GAME_TITLE.upper(), (510, 65))
        components.label(base, assets.font(28), GAME_EDITION, (510, 113), GOLD)
    pg.draw.line(base, GOLD, (0, 358), (1020, 358), 3)
    pg.draw.line(base, "#6395C8", (226, 390), (226, 660), 3)
    pg.draw.line(base, "#244574", (0, 691), (1020, 691))
    return base


def _plate(target, rect, color, cut=12):
    x, y, w, h = rect
    pg.draw.polygon(target, color, [(x+cut, y), (x+w-1, y), (x+w-cut-1, y+h-1), (x, y+h-1)])


class MainMenu:
    def __init__(self, screen, agents, assets=None, *, start=None):
        self.start = start
        self.selection = Selection()
        self.screen = screen
        self.agents = frozenset(agents)
        self.assets = assets or Assets()
        self.base = _background(self.assets)
        self.focus = 0
        self.hover = self.pressed = self.selected = None
        self.rects = [pg.Rect(190, 372+52*i+(8 if key == "exit" else 0), 640, 44)
                      for i, (key, _, _) in enumerate(OPTIONS)]
        self.font = self.assets.font(28, bold=True)
        self.small = self.assets.font(21)
        self.icons = []
        for key, _, _ in OPTIONS:
            try:
                icon = self.assets.image(f"menu/icons/{key}_24.png")
            except (OSError, pg.error):
                self.icons.append((None, None))
                continue
            dark = icon.copy()
            dark.fill(NAVY, special_flags=pg.BLEND_RGB_MULT)
            self.icons.append((icon, dark))

    def _locked(self, index):
        return OPTIONS[index][0] == "model" and "model" not in self.agents

    def _activate(self, index, screens):
        if self._locked(index):
            return
        if OPTIONS[index][0] == "exit":
            screens.pop()
        else:
            self.selected = index
            self.hover = None
            if index < 3 and self.start is not None:
                mode = ("manual", "simple", "model")[index]
                screens.push(CircuitSelector(self, mode, self.start))
            elif OPTIONS[index][0] in ("code", "info"):
                screens.push(InfoScreen(self.screen, self.assets, about=OPTIONS[index][0] == "info"))

    def handle(self, event, screens):
        if event.type == pg.QUIT:
            screens.pop()
        elif event.type == pg.KEYDOWN:
            self.pressed = self.hover = None
            if event.key == pg.K_ESCAPE:
                self.focus = len(OPTIONS)-1
            elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                self._activate(self.focus, screens)
            elif event.key in (pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
                back = event.key in (pg.K_UP, pg.K_LEFT) or (
                    event.key == pg.K_TAB and getattr(event, "mod", 0) & pg.KMOD_SHIFT)
                self.focus = (self.focus + (-1 if back else 1)) % len(OPTIONS)
        elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.hover = self.pressed = None
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            if event.type != pg.MOUSEMOTION and event.button != 1:
                return
            self.hover = next((i for i, r in enumerate(self.rects) if r.collidepoint(event.pos)), None)
            if self.hover is not None:
                self.focus = self.hover
            if event.type == pg.MOUSEBUTTONDOWN:
                self.pressed = self.hover
            elif event.type == pg.MOUSEBUTTONUP:
                if self.pressed is not None and self.pressed == self.hover:
                    self._activate(self.pressed, screens)
                self.pressed = None

    def update(self, elapsed):
        pass

    def _hint(self):
        key, _, hint = OPTIONS[self.focus]
        if self._locked(self.focus):
            return "Agente indisponível nesta instalação. Consulte Desenvolva seu agente."
        if key == "reflex" and "reflex" not in self.agents:
            return "Seguidor básico · simple · Não desvia de caixas."
        if self.focus == self.selected and key in ("wheel", "reflex", "model"):
            return "Confirme para escolher o circuito."
        return hint

    def _draw_option(self, index, rect):
        key, text, _ = OPTIONS[index]
        focus = self.focus == index
        selected = self.selected == index
        locked = self._locked(index)
        down = self.pressed == self.hover == index and not locked
        ink = NAVY if selected else WHITE
        face = GOLD if selected else ("#344661" if locked else COBALT)
        y = rect.centery
        if focus:
            _plate(self.screen, rect.inflate(8, 8), WHITE)
            _plate(self.screen, rect.inflate(4, 4), NAVY)
        if focus:
            pg.draw.polygon(self.screen, GOLD, [(161, y-10), (178, y), (161, y+10)])
        _plate(self.screen, rect, "#BF8123" if selected else "#08295E")
        top = rect if down else rect.inflate(0, -3).move(0, -1)
        _plate(self.screen, top, face)
        pg.draw.line(self.screen, WHITE if self.hover == index else "#5994E0",
                     (203, top.top), (828, top.top), 2)
        pg.draw.line(self.screen, ink, (254, y-11), (248, y+11))
        icon = self.icons[index][selected]
        if icon:
            self.screen.blit(icon, icon.get_rect(center=(226, y)))
        title = self.font.render(text, True, ink)
        self.screen.blit(title, title.get_rect(midleft=(270, y)))
        if locked:
            pg.draw.rect(self.screen, ink, (786, y-2, 16, 13), border_radius=2)
            pg.draw.rect(self.screen, ink, (788, y-11, 12, 16), 3, border_radius=6)
        elif key == "exit":
            for row in range(3):
                for col in range(5):
                    if (row+col) % 2 == 0:
                        pg.draw.rect(self.screen, ink, (774+6*col, y-9+6*row, 6, 6))
        else:
            for x in (778, 788, 798):
                pg.draw.line(self.screen, ink if focus or selected else "#5187CD",
                             (x, y+8), (x+5, y-8), 4)

    def draw(self):
        self.screen.blit(self.base, (0, 0))
        for index, rect in enumerate(self.rects):
            self._draw_option(index, rect)
        self.screen.blit(self.small.render(self._hint(), True, WHITE), (24, 699))
        hint = self.small.render("Setas   Navegar       Enter   Confirmar       Esc   Focar Sair", True, GOLD)
        self.screen.blit(hint, hint.get_rect(midright=(996, 706)))


def run_menu(agents, prepare):
    from ..render import RaceScreen, View

    def initial(screen):
        def start(path, mode):
            episode, record, finish = prepare(path, mode)
            view = View(screen, episode.env.track, mode == "manual", mode.upper(),
                        assets=menu.assets, menu=True)
            return RaceScreen(episode, view, record, menu=menu, on_finish=finish)

        menu = MainMenu(screen, agents, start=start)
        return menu

    run_window(GAME_NAME, initial)
