"""Circuit catalogue and static previews. No episode runs on this screen."""
from dataclasses import dataclass
from json import JSONDecodeError
from pathlib import Path

import pygame as pg

from ..circuit import Circuit
from . import components, environments, theme
from .theme import GOLD, NAVY, WHITE


CIRCUITS = Path(__file__).resolve().parents[2] / "circuits"
# Display metadata only. Geometry always comes from the selected JSON.
CATALOG = {
    "C1": ("Curvas suaves", "Fácil", "Siga a linha contínua nas retas e curvas largas."),
    "C2": ("Curvas alternadas", "Médio", "Ajuste a direção nas mudanças rápidas de curva."),
    "C3": ("Linha interrompida", "Difícil", "Recupere a linha após lacunas na reta e na curva."),
    "C3-mirror": ("Volta espelhada", "Difícil", "Compare a recuperação na reflexão integral de C3."),
    "C4": ("Desvio de caixas", "Difícil", "Contorne as duas caixas e retorne à linha."),

}
MODES = {"manual": "Jogo manual", "simple": "Seguidor básico · simple",
         "reflex": "Reativo simples · reflex", "model": "Com modelo · model"}


@dataclass
class Selection:
    circuit: str = "C1"
    policy: str = "reflex"


def preview(track: Circuit) -> pg.Surface:
    """Uniformly project nominal road, visible paint, gates and collision boxes."""
    image = pg.Surface((408*3, 264*3))
    image.fill(environments.surface_for(track.name)[1])
    xs = [p.real for p in track.points]
    ys = [p.imag for p in track.points]
    center = complex(min(xs)+max(xs), min(ys)+max(ys))/2
    margin = 2*(track.width+12)
    scale = min(image.get_width()/(max(xs)-min(xs)+margin),
                image.get_height()/(max(ys)-min(ys)+margin))

    def xy(p):
        offset = (p-center)*scale
        return round(612+offset.real), round(396+offset.imag)

    vertices = [xy(p) for p in track.points]
    for extra, color in ((6, NAVY), (4, WHITE), (0, theme.SLATE)):
        radius = round((track.width+extra)*scale)
        for a, b in track.edges:
            normal = (b-a)*1j/abs(b-a)*(track.width+extra)
            pg.draw.polygon(image, color, [xy(a+normal), xy(b+normal), xy(b-normal), xy(a-normal)])
        for point in vertices:
            pg.draw.circle(image, color, point, radius)
    for a, b in track.visible_edges():
        pg.draw.line(image, WHITE, xy(a), xy(b), max(1, round(track.ink*scale)))
    for gate in track.gates[:-1]:
        pg.draw.line(image, theme.MUTED, xy(gate.a), xy(gate.b), 3)
    for box in track.obstacles:
        x, y = xy(box.low)
        right, bottom = xy(box.high)
        area = pg.Rect(x, y, right-x, bottom-y)
        pg.draw.rect(image, "#FFB750", area)
        pg.draw.rect(image, NAVY, area, 2)
        pg.draw.line(image, "#82481E", area.topleft, area.bottomright, 4)
        pg.draw.line(image, "#82481E", area.topright, area.bottomleft, 4)
    finish = track.gates[-1]
    side = 1j*finish.forward
    size = track.width/5
    for row in range(-5, 5):
        for col in (-1, 0):
            origin = track.start + size*(row*side + col*finish.forward)
            corners = [xy(origin+size*d) for d in (0, side, side+finish.forward, finish.forward)]
            pg.draw.polygon(image, WHITE if (row+col) % 2 else NAVY, corners)
    return pg.transform.smoothscale(image, (408, 264))


class CircuitSelector:
    def __init__(self, menu, mode, start, directory=CIRCUITS):
        self.screen = menu.screen
        self.assets = menu.assets
        self.selection = menu.selection
        self.start = start
        self.directory = directory
        self.policies = [p for p in ("reflex", "simple") if p in menu.agents]
        if mode == "simple":
            if self.selection.policy not in self.policies:
                self.selection.policy = self.policies[0]
            mode = self.selection.policy
        self.mode = mode
        self.names = [name for name in CATALOG
                      if self.path(name).is_file()]
        self.focus = "list" if self.names else "back"
        self.groups = ["list"]
        if mode in self.policies and len(self.policies) > 1:
            self.groups.append("policy")
        self.groups.extend(("back", "start"))
        self.rects = {name: pg.Rect(48, 184+i*66, 418, 56)
                      for i, name in enumerate(self.names)}
        self.rects.update(back=pg.Rect(48, 611, 200, 50), start=pg.Rect(674, 611, 298, 50))
        if "policy" in self.groups:
            self.rects["policy"] = pg.Rect(740, 51, 232, 36)
        self.hover = self.pressed = self.confirm = None
        self.base = pg.Surface(theme.SIZE)
        self.base.fill(NAVY)
        self.base.blit(components.header(self.assets), (0, 0))
        self.name = self.track = self.thumbnail = None
        self.error = "Nenhum circuito disponível."
        if self.names:
            self._select(self.selection.circuit if self.selection.circuit in self.names else self.names[0])

    def path(self, name):
        return self.directory / (name + ".json")

    def _failure(self, exc):
        self.track = self.thumbnail = None
        self.focus = "list"
        if isinstance(exc, JSONDecodeError):
            cause = f"JSON inválido na linha {exc.lineno}."
        elif isinstance(exc, OSError):
            cause = "Não foi possível abrir o arquivo."
        elif isinstance(exc, KeyError):
            cause = f"Campo ausente: {exc.args[0]}"
        elif isinstance(exc, ValueError) and not isinstance(exc, UnicodeError):
            cause = str(exc)
        else:
            cause = "Verifique os dados do circuito."
        self.error = f"{self.name}.json · {cause}"

    def _select(self, name):
        self.name = name
        self.track = self.thumbnail = None
        try:
            track = Circuit.load(self.path(name))
            if track.name != name:
                raise ValueError("Identificador diferente do arquivo")
            self.thumbnail = preview(track)
        except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError) as exc:
            self._failure(exc)
            return
        self.track = track
        self.selection.circuit = name
        self.error = ""

    def _activate(self, target, screens):
        if target == "back":
            screens.pop()
        elif target == "policy":
            self.mode = self.policies[1-self.policies.index(self.mode)]
            self.selection.policy = self.mode
        elif target in self.names:
            self._select(target)
            self.focus = "list"
        elif target == "start" and self.track is not None:
            try:
                race = self.start(self.path(self.name), self.mode)
            except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError) as exc:
                self._failure(exc)
                return
            screens.replace_root(race)

    def handle(self, event, screens):
        if event.type == pg.QUIT:
            screens.close()
        elif event.type == pg.KEYDOWN:
            self.pressed = self.hover = None
            if event.key not in (pg.K_RETURN, pg.K_KP_ENTER):
                self.confirm = None
            if event.key == pg.K_ESCAPE:
                screens.pop()
            elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                if self.confirm is None:
                    self.confirm = (event.key, self.focus)
            elif event.key == pg.K_TAB:
                step = -1 if getattr(event, "mod", 0) & pg.KMOD_SHIFT else 1
                self.focus = self.groups[(self.groups.index(self.focus)+step) % len(self.groups)]
            elif event.key in (pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT):
                step = -1 if event.key in (pg.K_UP, pg.K_LEFT) else 1
                if self.focus == "policy" and event.key in (pg.K_LEFT, pg.K_RIGHT):
                    self._activate("policy", screens)
                elif self.names:
                    self.focus = "list"
                    self._select(self.names[(self.names.index(self.name)+step) % len(self.names)])
        elif event.type == pg.KEYUP and self.confirm and event.key == self.confirm[0]:
            _, group = self.confirm
            self.confirm = None
            if group == self.focus:
                self._activate("start" if group == "list" else group, screens)
        elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.pressed = self.hover = self.confirm = None
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            if event.type != pg.MOUSEMOTION and event.button != 1:
                return
            self.confirm = None
            self.hover = next((k for k, r in self.rects.items() if r.collidepoint(event.pos)), None)
            if self.hover:
                self.focus = "list" if self.hover in self.names else self.hover
            if event.type == pg.MOUSEBUTTONDOWN:
                self.pressed = self.hover
            elif event.type == pg.MOUSEBUTTONUP:
                if self.pressed and self.pressed == self.hover:
                    self._activate(self.pressed, screens)
                self.pressed = None

    def update(self, elapsed):
        pass

    def draw(self):
        screen = self.screen
        screen.blit(self.base, (0, 0))
        label = self.assets.font(25, bold=True)
        small = self.assets.font(21)

        def text(value, x, y, font=small, color=WHITE, right=False):
            img = font.render(value, True, color)
            rect = img.get_rect(midright=(x, y)) if right else img.get_rect(midleft=(x, y))
            screen.blit(img, rect)

        text(MODES[self.mode], 972, 26, label, GOLD, True)
        if self.mode == "simple" and "policy" in self.groups:
            text("Não desvia de caixas", 713, 69, small, WHITE, True)
        if "policy" not in self.groups:
            hint = "Não desvia de caixas" if self.mode == "simple" else "Modo de condução"
            text(hint, 972, 65, small, WHITE, True)
        text("ESCOLHA O CIRCUITO", 48, 151, self.assets.font(34, bold=True))
        text("PRÉVIA DA VOLTA", 530, 151, label)
        components.panel(screen, (508, 184, 464, 386), "#112E54", 14)
        if self.thumbnail:
            screen.blit(self.thumbnail, (536, 200))
            title, level, challenge = CATALOG[self.name]
            text(title, 536, 494, label)
            text(level, 944, 494, small, GOLD, True)
            text(challenge, 536, 537)
        if self.error:
            text("CIRCUITO INDISPONÍVEL", 536, 290, label, GOLD)
            message = " ".join(self.error.split())[:100]
            while small.size(message)[0] > 402:
                message = message[:-2]+"…"
            text(message, 536, 336)
            hint = "Escolha outra pista ou volte ao menu." if len(self.names) > 1 else "Volte ao menu com Esc."
            text(hint, 536, 381, small, theme.CYAN)
        buttons = {"policy": "Trocar política", "back": "Voltar",
                   "start": "Preparar largada" if self.track else "Indisponível"}
        for key, rect in self.rects.items():
            selected = key == self.name
            focus = self.hover == key or (self.hover is None and
                    (self.focus == key or (self.focus == "list" and selected)))
            active = selected or (key == "start" and self.track is not None)
            ink = components.button(screen, rect, active=active, focus=focus,
                                    pressed=self.pressed == self.hover == key,
                                    enabled=key != "start" or self.track is not None)
            if key in self.names:
                text(key, rect.x+19, rect.centery, small, ink)
                text(CATALOG[key][0], rect.x+126, rect.centery, label, ink)
                if selected:
                    y = rect.centery
                    pg.draw.polygon(screen, ink, [(438,y-7),(448,y),(438,y+7)])
            else:
                components.label(screen, label, buttons[key], rect.center, ink)
        components.label(screen, small, "Setas   Escolher      Tab   Mudar foco      Enter   Confirmar      Esc   Voltar",
                         (510, 694))
