"""Private episode events, sampled only after a completed simulation step."""
import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .environment import StepResult


@dataclass(frozen=True)
class LineEvent:
    kind: str
    step: int
    duration: float | None = None


class LineTracker:
    def __init__(self):
        self.events: list[LineEvent] = []
        self.lost_at = None
        self.streak = 0

    def update(self, step: int, detected: bool, dt: float) -> None:
        if not detected:
            self.streak = 0
            if self.lost_at is None:
                self.lost_at = step
                self.events.append(LineEvent("loss", step))
        elif self.lost_at is not None:
            self.streak += 1
            if self.streak == 2:
                self.events.append(LineEvent("recovery", step, (step-self.lost_at)*dt))
                self.lost_at = None
                self.streak = 0


@dataclass(frozen=True)
class EpisodeRecord:
    agent: str
    scenario: str
    seed: int | None
    success: int
    termination_reason: str
    steps: int
    sim_time: float
    progress: float
    collisions: int
    off_track: int
    line_losses: int
    line_recoveries: int
    mean_recovery_time: float | None

    @classmethod
    def collect(cls, agent: str, scenario: str, seed: int | None,
                result: "StepResult", events: list[LineEvent]) -> "EpisodeRecord":
        reason = result.termination_reason
        if reason is None:
            raise ValueError("Episódio ainda em andamento")
        durations = [e.duration for e in events if e.kind == "recovery"]
        return cls(agent, scenario, seed, int(result.success), reason, result.steps,
                   result.sim_time, result.progress, int(reason == "collision"),
                   int(reason == "off_track"), sum(e.kind == "loss" for e in events),
                   len(durations), sum(durations)/len(durations) if durations else None)


def write_csv(path: Path, rows: list[EpisodeRecord]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[f.name for f in fields(EpisodeRecord)])
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)


def summarize(records: list[EpisodeRecord]) -> dict[str, float | int | None]:
    """One agent, equally weighted deterministic conditions, pooled events."""
    rows = []
    seen = set()
    for row in records:
        if row.termination_reason == "interrupted":
            continue
        if row.agent != "manual" and row.scenario in seen:
            continue
        seen.add(row.scenario)
        rows.append(row)
    count = len(rows)
    laps = [r.sim_time for r in rows if r.success]
    losses = sum(r.line_losses for r in rows)
    recoveries = sum(r.line_recoveries for r in rows)
    duration = sum(r.line_recoveries * r.mean_recovery_time for r in rows
                   if r.mean_recovery_time is not None)
    collisions = sum(r.collisions for r in rows)
    exits = sum(r.off_track for r in rows)
    return {
        "evaluated": count,
        "completion_rate": len(laps)/count if count else None,
        "mean_progress_pct": sum(r.progress for r in rows)/count if count else None,
        "mean_lap_s": sum(laps)/len(laps) if laps else None,
        "collisions": collisions,
        "collision_rate": collisions/count if count else None,
        "off_track": exits,
        "off_track_rate": exits/count if count else None,
        "line_losses": losses,
        "line_recoveries": recoveries,
        "recovery_rate": recoveries/losses if losses else None,
        "mean_recovery_s": duration/recoveries if recoveries else None,
    }
