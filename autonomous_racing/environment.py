from cmath import rect
from dataclasses import dataclass, replace
from math import pi

from . import sensors
from .evaluation import LineTracker
from .circuit import Circuit
from .contracts import Action, Observation

DT = 1/60
SPEED = 60
TURN = pi/60


@dataclass(frozen=True)
class Config:
    max_steps: int = 6000

    def __post_init__(self):
        if type(self.max_steps) is not int or self.max_steps <= 0:
            raise ValueError("Limite de passos inválido")


@dataclass(frozen=True)
class StepResult:
    observation: Observation
    steps: int = 0
    progress: float = 0
    termination_reason: str | None = None

    @property
    def done(self):
        return self.termination_reason is not None

    @property
    def success(self):
        return self.termination_reason == "lap_complete"

    @property
    def sim_time(self):
        return self.steps * DT


@dataclass(frozen=True)
class Snapshot:
    center: complex
    heading: float
    sensors: tuple[complex, ...]
    passed: int
    result: StepResult


class Crossings:
    def __init__(self, track: Circuit):
        self.gates = track.gates
        self.passed = 0
        self.pending = set()

    def advance(self, start: complex, end: complex) -> bool:
        hits = []
        for i, gate in enumerate(self.gates):
            a, b = gate.side(start), gate.side(end)
            if b == 0 and gate.contains(end) and (a < 0 or (a == 0 and i in self.pending)):
                self.pending.add(i)
                continue
            if b > 0 and (a < 0 or (a == 0 and i in self.pending)):
                t = -a/(b-a)
                if gate.contains(start + t*(end-start)):
                    hits.append((t, i))
            self.pending.discard(i)
        for _, index in sorted(hits):
            if index == self.passed:
                if index == len(self.gates)-1:
                    return True
                self.passed += 1
        return False


class Environment:
    def __init__(self, circuit: Circuit, config: Config = Config()):
        self.track = circuit
        self.config = config
        self.result = None

    def reset(self, seed: int | None = None) -> Observation:
        self.center, self.heading = self.track.start, self.track.heading
        self.crossings = Crossings(self.track)
        self.tracker = LineTracker()
        obs = sensors.observe(self.track, self.center, self.heading)
        if not any(obs.line) or not self.track.safe(self.center, self.center):
            raise ValueError("Largada sem linha ou fora da pista")
        self.result = StepResult(obs)
        return obs

    def snapshot(self) -> Snapshot:
        if self.result is None:
            raise RuntimeError("Inicialize o ambiente")
        return Snapshot(self.center, self.heading, sensors.points(self.center, self.heading),
                        self.crossings.passed, self.result)

    def _require_active(self):
        if self.result is None or self.result.done:
            raise RuntimeError("Episódio inativo")

    def interrupt(self) -> StepResult:
        self._require_active()
        self.result = replace(self.result, termination_reason="interrupted")
        return self.result

    def step(self, action: Action) -> StepResult:
        self._require_active()
        if not isinstance(action, Action):
            raise ValueError("Ação inválida")
        start = self.center
        if action == Action.LEFT:
            self.heading -= TURN
        elif action == Action.RIGHT:
            self.heading += TURN
        if action != Action.STOP:
            self.center += rect(SPEED*DT, self.heading)

        steps = self.result.steps + 1
        reason = None
        if self.track.collision(start, self.center):
            reason = "collision"
        elif not self.track.safe(start, self.center):
            reason = "off_track"
        elif self.crossings.advance(start, self.center):
            reason = "lap_complete"
        elif steps >= self.config.max_steps:
            reason = "step_limit"
        progress = 100 if reason == "lap_complete" else self.track.progress[self.crossings.passed]
        obs = sensors.observe(self.track, self.center, self.heading)
        self.tracker.update(steps, any(obs.line), DT)
        self.result = StepResult(obs, steps, progress, reason)
        return self.result
