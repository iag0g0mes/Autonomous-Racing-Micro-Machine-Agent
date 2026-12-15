"""Terminal panel for one attempt, with values supplied by the evaluator."""
import pygame as pg

from ..evaluation import EpisodeRecord, summarize
from . import components
from .theme import COBALT, CYAN, GOLD, LIME, MUTED, NAVY, ORANGE, WHITE


REASONS = {
    "lap_complete": ("VOLTA COMPLETA", LIME),
    "collision": ("COLISÃO COM OBSTÁCULO", ORANGE),
    "off_track": ("FORA DA PISTA", ORANGE),
    "step_limit": ("LIMITE DE PASSOS", GOLD),
    "interrupted": ("EPISÓDIO INTERROMPIDO", CYAN),
}


def seconds(value):
    return "—" if value is None else f"{value:.3f} s"


def _icon(screen, reason, color):
    """Distinct silhouettes for finish, impact, departure, clock and stop."""
    x, y = 248, 273
    if reason == "lap_complete":
        pg.draw.line(screen, color, (x-12, y-10), (x-12, y+12), 2)
        for i in range(4):
            for j in range(3):
                if (i+j) % 2 == 0:
                    pg.draw.rect(screen, color, (x-10+6*i, y-10+6*j, 6, 6))
    elif reason == "collision":
        pg.draw.polygon(screen, color, [(x, y-14), (x-15, y+11), (x+15, y+11)])
        pg.draw.line(screen, NAVY, (x, y-5), (x, y+2), 3)
        pg.draw.circle(screen, NAVY, (x, y+6), 2)
    elif reason == "off_track":
        for dx in (-11, 2):
            pg.draw.line(screen, color, (x+dx, y-12), (x+dx, y+12), 2)
        pg.draw.line(screen, color, (x-6, y+5), (x+13, y-6), 3)
        pg.draw.lines(screen, color, False, [(x+5, y-8), (x+14, y-7), (x+11, y+2)], 3)
    elif reason == "step_limit":
        pg.draw.circle(screen, color, (x, y), 13, 2)
        pg.draw.lines(screen, color, False, [(x, y-8), (x, y), (x+6, y+3)], 2)
    else:
        pg.draw.circle(screen, color, (x, y), 13, 2)
        pg.draw.rect(screen, color, (x-5, y-5, 10, 10))


class ResultPanel:
    def __init__(self, record: EpisodeRecord):
        self.record = record
        metrics = summarize([record])
        rate = metrics["recovery_rate"]
        self.rows = (
            (("TEMPO SIMULADO", seconds(record.sim_time)),
             ("TEMPO DE VOLTA", seconds(metrics["mean_lap_s"])),
             ("PASSOS", str(record.steps)),
             ("PROGRESSO", f"{record.progress:.1f}%")),
            (("PERDAS", str(record.line_losses)),
             ("RECUPERAÇÕES", str(record.line_recoveries)),
             ("TAXA DE RECUP.", "—" if rate is None else f"{rate:.1%}"),
             ("MÉDIA DE RECUP.", seconds(record.mean_recovery_time))),
        )

    def draw(self, screen, label, action):
        record = self.record
        reason = record.termination_reason
        title, color = REASONS[reason]
        components.panel(screen, (216, 250, 588, 198), NAVY)
        components.panel(screen, (225, 253, 570, 40), "#112E54", radius=8)
        _icon(screen, reason, color)
        label(title, 434, 274, 28, color)
        note = "FORA DA AVALIAÇÃO" if reason == "interrupted" else f"VOLTA   {record.success} / 1"
        label(note, 701, 274, 20, WHITE)
        for y, row in zip((310, 366), self.rows):
            for x, (name, value) in zip((296, 446, 586, 725), row):
                label(name, x, y, 20, MUTED)
                label(value, x, y+24, 28, WHITE)
        for y in (351, 407, 442):
            pg.draw.line(screen, COBALT, (226, y), (794, y), 2)
        label(f"Colisões   {record.collisions}", 306, 426, 22)
        label(f"Saídas   {record.off_track}", 483, 426, 22)
        label(f"Ação   {action.name if action else '—'}", 683, 426, 22, GOLD)
