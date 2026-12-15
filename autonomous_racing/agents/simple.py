from ..contracts import Action, Observation


class SimpleAgent:
    __slots__ = ()

    def reset(self) -> None:
        pass

    def act(self, observation: Observation) -> Action:
        left, near_left, center, near_right, right = observation.line
        if not center:
            if left or near_left:
                return Action.LEFT
            if right or near_right:
                return Action.RIGHT
        return Action.STRAIGHT
