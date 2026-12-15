"""Optional Pygame front end. Drawing uses only copies of episode data."""

import pygame as pg

from . import GAME_NAME, GAME_TITLE
from .circuit import Circuit
from .contracts import Action
from .environment import DT, Snapshot
from .ui.race import PANEL, fit_scale, draw_vehicle, track_surface, vehicle, xy
from .ui import components, theme
from .ui.assets import Assets
from .ui.results import REASONS, ResultPanel
from .ui.screens import run_window
from .ui.theme import COBALT, GOLD, LIME, MUTED, NAVY, ORANGE, SIZE, WHITE


def manual_action(keys) -> Action:
    if keys[pg.K_SPACE]:
        return Action.STOP
    if keys[pg.K_LEFT] != keys[pg.K_RIGHT]:
        return Action.LEFT if keys[pg.K_LEFT] else Action.RIGHT
    return Action.STRAIGHT


class View:
    def __init__(self, screen: pg.Surface, track: Circuit, manual: bool, mode="SIMPLE",
                 *, assets=None, menu=False):
        self.screen = screen
        self.assets = assets or Assets()
        self.fonts = {n: self.assets.font(n) for n in (20, 22, 24, 28, 32, 38)}
        self.track = track
        self.scale = fit_scale(track)
        self.manual = manual
        self.mode = "MANUAL" if manual else "AUTÔNOMO   /   " + mode
        self.last_action = None
        self.events = ()
        self.hover = self.pressed = None
        self.error = None
        self.buttons = {}
        self.summary = None
        self.focus = pg.K_r
        self.menu = menu
        self.car = vehicle(self.assets, track.name)
        self.base = pg.Surface(SIZE)
        self.base.fill(NAVY)
        self.base.blit(track_surface(track, self.assets), (0, 0))
        components.panel(self.base, PANEL, NAVY, radius=20)
        pg.draw.rect(self.base, COBALT, PANEL, 3, border_radius=20)
        try:
            logo = self.assets.image("brand/wordmark.png", (220, 44))
            self.base.blit(logo, logo.get_rect(center=(333, 219)))
        except (OSError, pg.error):
            components.label(self.base, self.fonts[24], GAME_TITLE.upper(), (333, 219))
        for y in (246, 334, 386, 444):
            pg.draw.line(self.base, GOLD if y == 246 else COBALT, (226, y), (794, y), 2)

    def label(self, text, x, y, size=24, color=WHITE):
        components.label(self.screen, self.fonts[size], text, (x, y), color)

    def instruments(self, result, status, show):
        self.label(self.track.name, 514, 220, 32, GOLD)
        self.label(self.mode, 682, 220, 20)
        if self.summary is not None:
            self.summary.draw(self.screen, self.label, self.last_action)
            self.readings(result, show, y=465)
            return
        values = (("TEMPO SIMULADO", f"{result.sim_time:.2f} s"),
                  ("PASSOS", str(result.steps)), ("PROGRESSO", f"{result.progress:.1f}%"),
                  ("VOLTA", f"{int(result.success)} / 1"))
        for x, (name, value) in zip((308, 454, 604, 746), values):
            self.label(name, x, 267, 20, MUTED)
            self.label(value, x, 301, 38)
        pg.draw.rect(self.screen, COBALT, (534, 321, 140, 4))
        pg.draw.rect(self.screen, LIME, (534, 321, round(1.4*result.progress), 4))
        if self.error:
            self.label("ERRO NA DECISÃO", 350, 361, 28, ORANGE)
            self.label(self.error, 642, 361, 20)
        else:
            self.decision(result, status)
        self.readings(result, show)
        reason = result.termination_reason
        counts = [sum(e.kind == kind for e in self.events) for kind in ("loss", "recovery")]
        counts.extend((int(reason == "collision"), int(reason == "off_track")))
        for x, title, count in zip((285, 435, 594, 732),
                                   ("Perdas", "Recuperações", "Colisões", "Saídas"), counts):
            self.label(f"{title}   {count}", x, 467, 24)

    def decision(self, result, status):
        title, color = REASONS.get(result.termination_reason, (status, LIME))
        self.label(title, 368, 361, 32, color)
        self.label("AÇÃO", 590, 361, 20, MUTED)
        self.label(self.last_action.name if self.last_action else "—", 706, 361, 24, GOLD)

    def readings(self, result, show, y=416):
        if show:
            self.label("LINHA", 252, y, 20, MUTED)
            for i, bit in enumerate(result.observation.line):
                x = 302+36*i
                pg.draw.circle(self.screen, LIME if bit else COBALT, (x, y), 14)
                self.label(str(int(bit)), x, y+1, 24, NAVY if bit else WHITE)
            self.label("DIST. (u)", 514, y, 20, MUTED)
            for i, hit in enumerate(result.observation.distances):
                x = 583+82*i
                self.label("EFD"[i], x, y, 20, theme.CYAN)
                self.label("—" if hit is None else f"{hit:.1f}", x+33, y)
        else:
            self.label("SENSORES OCULTOS", 510, y, 20, MUTED)

    def controls(self, done, status, show):
        labels = {}
        if not done and not self.error:
            if status == "EM PISTA":
                labels[pg.K_p] = "P   Pausar"
            elif status == "PAUSA":
                labels[pg.K_p] = "P   Retomar"
            else:
                labels[pg.K_RETURN] = "Enter   Iniciar"
            if status in ("PAUSA", "EM PISTA"):
                labels[pg.K_i] = "I   Encerrar"
        labels[pg.K_r] = "R   Repetir" if done else "R   Reiniciar"
        if done and self.menu:
            labels[pg.K_c] = "C   Trocar circuito"
        labels[pg.K_s] = "S   Ocultar sensores" if show else "S   Ver sensores"
        if self.menu:
            labels[pg.K_m] = "M   Menu"
        labels[pg.K_ESCAPE] = "Esc   Sair"
        driving = self.manual and not done
        if driving and len(labels) > 5:
            labels[pg.K_s] = "S   Sensores"
        if driving:
            self.label("Setas virar   Espaço parar", 904, 690, 20)
        width = (780 if driving else 996)//len(labels)
        self.buttons.clear()
        for i, (key, text) in enumerate(labels.items()):
            area = pg.Rect(14+i*width, 670, width-6, 40)
            self.buttons[key] = area
            active = area.collidepoint(self.hover) if self.hover else i == 0
            if done:
                active = key == self.focus
            ink = components.button(self.screen, area, active=active, focus=active,
                                    pressed=self.pressed == key and active)
            self.label(text, *area.center, 20, ink)

    def draw(self, state: Snapshot, status: str, show: bool):
        self.screen.blit(self.base, (0, 0))
        for i, gate in enumerate(self.track.gates[:-1]):
            color = LIME if i < state.passed else WHITE
            self.label(f"{i+1:02}", *xy(gate.a + (gate.a-gate.b)*0.25, self.scale), 20, color)
        draw_vehicle(self.screen, state, self.car, show, self.scale)
        # Long rays can reach the central instruments or footer.
        self.screen.blit(self.base, PANEL, PANEL)
        self.screen.blit(self.base, (0, 660), (0, 660, 1020, 60))
        self.instruments(state.result, status, show)
        self.controls(state.result.done, status, show)


def advance_frame(episode, balance: float, elapsed: float, *, held=None) -> float:
    balance += elapsed
    while balance >= DT and not episode.env.result.done:
        action = None
        if episode.agent is None:
            keys = pg.key.get_pressed()
            if held:
                held.intersection_update(k for k in held if keys[k])
                keys = {k: keys[k] and k not in held for k in (pg.K_LEFT, pg.K_RIGHT, pg.K_SPACE)}
            action = manual_action(keys)
        episode.advance(action)
        balance -= DT
    return balance


class RaceScreen:
    """Race controls shared by CLI and menu sessions."""

    def __init__(self, episode, view, on_restart, *, menu=None, on_finish=None):
        self.held = set()
        if menu is not None and episode.agent is None:
            keys = pg.key.get_pressed()
            self.held = {k for k in (pg.K_LEFT, pg.K_RIGHT) if keys[k]}
        self.menu = menu
        self.on_finish = on_finish
        self.summary = None
        self.error = None
        self.pressed = None
        self.episode = episode
        self.view = view
        self.on_restart = on_restart
        self.status = "ENTER PARA INICIAR"
        self.show = True
        self.balance = 0
        self.resuming = False

    def handle(self, event, screens):
        env = self.episode.env
        if event.type == pg.QUIT:
            key = pg.K_ESCAPE
        elif event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            self.pressed = self.view.hover = None
            return
        elif event.type == pg.KEYUP:
            self.held.discard(event.key)
            return
        elif event.type == pg.KEYDOWN:
            self.pressed = self.view.hover = None
            key = pg.K_RETURN if event.key == pg.K_KP_ENTER else event.key
            if self.summary is not None:
                if key in (pg.K_LEFT, pg.K_RIGHT, pg.K_UP, pg.K_DOWN, pg.K_TAB):
                    keys = list(self.view.buttons)
                    back = key in (pg.K_LEFT, pg.K_UP) or (
                        key == pg.K_TAB and getattr(event, "mod", 0) & pg.KMOD_SHIFT)
                    index = keys.index(self.view.focus)
                    self.view.focus = keys[(index + (-1 if back else 1)) % len(keys)]
                    return
                if key == pg.K_RETURN:
                    key = self.view.focus
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            if event.type != pg.MOUSEMOTION and event.button != 1:
                return
            self.view.hover = event.pos
            key = next((k for k, area in self.view.buttons.items() if area.collidepoint(event.pos)), None)
            if self.summary is not None and key is not None:
                self.view.focus = key
            if event.type == pg.MOUSEMOTION:
                return
            if event.type == pg.MOUSEBUTTONDOWN:
                self.pressed = key
                return
            pressed, self.pressed = self.pressed, None
            if key is None or pressed != key:
                return
        else:
            return
        change = key == pg.K_c and self.summary is not None and self.menu is not None
        if key == pg.K_ESCAPE or change or (key == pg.K_m and self.menu is not None):
            if not env.result.done:
                env.interrupt()
            if self.on_finish:
                self.on_finish()
            if key == pg.K_m or change:
                screens.replace_root(self.menu)
                if change:
                    from .ui.selector import CircuitSelector
                    screens.push(CircuitSelector(self.menu, self.episode.name, self.menu.start))
            else:
                screens.pop()
        elif (key == pg.K_i and self.status in ("PAUSA", "EM PISTA")
              and not env.result.done and not self.error):
            env.interrupt()
        elif key == pg.K_s:
            self.show = not self.show
        elif key == pg.K_r:
            if self.on_restart is not None:
                if not env.result.done:
                    env.interrupt()
                self.on_restart()
            self.episode.reset()
            self.summary = None
            self.error = None
            self.status, self.balance = "ENTER PARA INICIAR", 0
        elif not self.error and not env.result.done and key in (pg.K_RETURN, pg.K_p):
            pause = key == pg.K_p and self.status == "EM PISTA"
            self.status = "PAUSA" if pause else "EM PISTA"
            self.resuming = True

    def update(self, elapsed):
        if self.status == "EM PISTA" and not self.episode.env.result.done:
            try:
                elapsed = 0 if self.resuming else elapsed
                self.balance = advance_frame(self.episode, self.balance, elapsed, held=self.held)
            except ValueError as exc:
                if str(exc) != "Ação inválida":
                    raise
                self.error = "Ação inválida. R para reiniciar."
                self.status = "PAUSA"
        self.resuming = False

    def draw(self):
        if self.episode.env.result.done and self.summary is None:
            self.summary = ResultPanel(self.episode.record())
            self.view.focus = pg.K_r
            self.pressed = self.view.hover = None
        self.view.summary = self.summary
        self.view.error = self.error
        self.view.pressed = self.pressed
        self.view.last_action = self.episode.last_action
        self.view.events = tuple(self.episode.env.tracker.events)
        self.view.draw(self.episode.env.snapshot(), self.status, self.show)


def run(episode, mode="SIMPLE", on_restart=None):
    def initial(screen):
        view = View(screen, episode.env.track, episode.agent is None, mode)
        return RaceScreen(episode, view, on_restart)

    run_window(f"{GAME_NAME}  /  {episode.env.track.name}", initial)
