"""Read-only, paginated guide and project information."""
import pygame as pg

from ..contracts import Action
from . import components
from .guide_content import ABOUT, GUIDE
from .theme import COBALT, CYAN, GOLD, LIME, NAVY, SIZE, WHITE

CARD = "#11294B"


class InfoScreen:
    def __init__(self, screen, assets, *, about=False):
        self.screen = screen
        self.assets = assets
        self.about = about
        self.content = ABOUT if about else GUIDE
        self.names = tuple(self.content)
        self.page = 0
        self.hover = self.pressed = None
        self.back = pg.Rect(810, 650, 166, 46)
        widths = (158, 244, 176, 167, 155) if about else (147, 137, 112, 129, 203, 164)
        self.tabs = []
        x = 44
        for width in widths:
            self.tabs.append(pg.Rect(x, 113, width, 42))
            x += width + 8
        self.pages = {}
        self.header = components.header(assets)
        title = "Sobre o simulador" if about else "Desenvolva seu agente"
        components.label(self.header, assets.font(40, bold=True), title, (710, 51))

    def _image(self, target, path, area):
        try:
            image = self.assets.image(path, area.size)
        except (OSError, pg.error):
            return False
        target.blit(image, image.get_rect(center=area.center))
        return True

    def _text(self, target, body, x, y, width, size=24, color=WHITE, bold=False):
        font = self.assets.font(size, bold=bold)
        for paragraph in body.splitlines():
            line = ""
            for word in paragraph.split(" "):
                candidate = line + " " + word if line else word
                if line and font.size(candidate)[0] > width:
                    target.blit(font.render(line, True, color), (x, y))
                    y += size
                    line = word
                else:
                    line = candidate
            indent = len(paragraph) - len(paragraph.lstrip())
            target.blit(font.render(line, True, color), (x + indent*5, y))
            y += size
        return y

    def _sections(self, page, sections, x, y, width, size=24):
        for title, body in sections:
            y = self._text(page, title, x, y, width, 26, GOLD, True) + 5
            code = body.startswith(("def ", "agents[", "python3 ", "obs =", "https:"))
            y = self._text(page, body, x, y, width, 21 if code else size,
                           LIME if code else WHITE) + 15
        return y-15

    def _columns(self, page, columns):
        for x, column in zip((44, 516), columns):
            components.panel(page, (x, 174, 460, 458), CARD, 16)
            self._sections(page, column, x+19, 194, 422)

    def _actions(self, page, data):
        self._sections(page, data[:1], 48, 180, 920)
        for i, (action, title, body) in enumerate(data[1:]):
            x, y = 44 + i%2*472, 275 + i//2*182
            components.panel(page, (x, y, 460, 170), CARD, 16)
            components.panel(page, (x+16, y+24, 86, 122), NAVY, 12)
            cx = x+59
            if action == Action.STOP:
                pg.draw.rect(page, CYAN, (cx-15, y+67, 30, 30), border_radius=4)
            else:
                side = {Action.LEFT: -1, Action.RIGHT: 1, Action.STRAIGHT: 0}[action]
                tip = pg.Vector2(cx+side*24, y+51)
                direction = pg.Vector2(side, -1).normalize()
                base = tip-direction*20
                normal = direction.rotate(90)*14
                pg.draw.lines(page, CYAN, False, [(cx, y+119), (cx, y+51+abs(side)*24), tip], 7)
                pg.draw.polygon(page, CYAN, [tip, base+normal, base-normal])
            self._text(page, title, x+122, y+22, 320, 27, GOLD, True)
            self._text(page, f"Action.{action.name}", x+122, y+56, 320, 22, LIME)
            self._text(page, body, x+122, y+88, 320)

    def _architectures(self, page, data):
        for x, (heading, body, nodes) in zip((44, 516), data[:2]):
            components.panel(page, (x, 174, 460, 410), CARD, 16)
            self._sections(page, [(heading, body)], x+19, 192, 422, 23)
            step = 184//(len(nodes)-1)
            for i, node in enumerate(nodes):
                y = 360 + i*step
                if i:
                    pg.draw.line(page, CYAN, (x+230, y-step+16), (x+230, y-19), 3)
                    pg.draw.polygon(page, CYAN, [(x+224, y-23), (x+236, y-23), (x+230, y-16)])
                components.panel(page, (x+24, y-15, 412, 31), COBALT, 8)
                components.label(page, self.assets.font(22), node, (x+230, y), WHITE)
        self._text(page, data[-1], 50, 600, 920, 22, CYAN)

    def _cars(self, page, data):
        for i, (car, name, description) in enumerate(data[:3]):
            x = 44+i*314
            components.panel(page, (x, 174, 304, 410), CARD, 16)
            self._image(page, f"promo/{car}.png", pg.Rect(x+8, 176, 288, 186))
            self._image(page, f"race/{car}.png", pg.Rect(x+224, 310, 68, 68))
            self._sections(page, [(name, description)], x+16, 385, 272, 23)
        self._text(page, data[-1], 50, 600, 920, 22, CYAN)

    def _compose(self):
        page = pg.Surface(SIZE)
        page.fill(NAVY)
        page.blit(self.header, (0, 0))
        name = self.names[self.page]
        data = self.content[name]
        if name == "Sensores":
            self._columns(page, data)
            if not self._image(page, "guide/sensor_detail.png", pg.Rect(526, 183, 440, 440)):
                self._columns_right_example(page)
        elif name == "Ações":
            self._actions(page, data)
        elif name == "O projeto":
            components.panel(page, (44, 174, 932, 458), CARD, 16)
            self._sections(page, data[:1], 65, 210, 415)
            self._image(page, "promo/banner_scene.png", pg.Rect(60, 295, 420, 230))
            self._sections(page, data[1:], 516, 198, 436)
        elif name == "Agentes inteligentes":
            self._architectures(page, data)
        elif name == "Inspirações":
            for i, section in enumerate(data):
                y = 174 + 157*i
                components.panel(page, (44, y, 932, 144), CARD, 16)
                self._sections(page, [section], 68, y+18, 884)
        elif name == "Os carros":
            self._cars(page, data)
        else:
            self._columns(page, data)
        hint = "Setas ou Tab   Mudar de aba       Enter ou Esc   Voltar"
        page.blit(self.assets.font(23).render(hint, True, CYAN), (44, 664))
        return page

    def _columns_right_example(self, page):
        components.panel(page, (516, 174, 460, 458), CARD, 16)
        self._sections(page, [("Exemplo", "Linha     0  0  1  0  0\nDistâncias     None, 32, None"),
                              ("O que o carro percebe?",
                               "A linha passa pelo ponto central e há uma caixa a 32 unidades à frente. Os raios laterais não detectam caixas dentro do alcance.")],
                       535, 194, 422)

    def draw(self):
        if self.page not in self.pages:
            self.pages[self.page] = self._compose()
        self.screen.blit(self.pages[self.page], (0, 0))
        for i, area in enumerate([*self.tabs, self.back]):
            back = area == self.back
            active = back or i == self.page
            ink = components.button(self.screen, area, active=active, focus=self.hover == i,
                                    pressed=self.pressed == i == self.hover)
            if not back and active:
                pg.draw.line(self.screen, GOLD, (area.x+12, area.bottom+5),
                             (area.right-12, area.bottom+5), 2)
            label = "Voltar" if back else f"{i+1}   {self.names[i]}"
            components.label(self.screen, self.assets.font(22, bold=True), label,
                             area.center, ink)

    def handle(self, event, screens):
        if event.type == pg.QUIT:
            screens.close()
        elif event.type == pg.KEYDOWN:
            self.hover = self.pressed = None
            if event.key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_ESCAPE):
                screens.pop()
            elif self.tabs and event.key in (pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN, pg.K_TAB):
                prev = event.key in (pg.K_LEFT, pg.K_UP) or (
                    event.key == pg.K_TAB and getattr(event, "mod", 0) & pg.KMOD_SHIFT)
                self.page = (self.page + (-1 if prev else 1)) % len(self.tabs)
        elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.hover = self.pressed = None
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            if event.type != pg.MOUSEMOTION and event.button != 1:
                return
            self.hover = next((i for i, area in enumerate([*self.tabs, self.back])
                               if area.collidepoint(event.pos)), None)
            if event.type == pg.MOUSEBUTTONDOWN:
                self.pressed = self.hover
            elif event.type == pg.MOUSEBUTTONUP:
                if self.pressed is not None and self.pressed == self.hover:
                    if self.hover == len(self.tabs):
                        screens.pop()
                    else:
                        self.page = self.hover
                self.pressed = None

    def update(self, elapsed):
        pass
