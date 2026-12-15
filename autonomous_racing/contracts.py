from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol


class Action(Enum):
    LEFT = auto()
    STRAIGHT = auto()
    RIGHT = auto()
    STOP = auto()


@dataclass(frozen=True, slots=True)
class Observation:
    line: tuple[int, int, int, int, int]
    distances: tuple[float | None, float | None, float | None] = (None, None, None)


class Agent(Protocol):
    def reset(self) -> None: ...
    def act(self, observation: Observation) -> Action: ...
