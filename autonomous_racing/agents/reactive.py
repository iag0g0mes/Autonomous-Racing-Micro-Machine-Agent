"""T1. Agente reativo simples, registrado como reflex."""
from ..contracts import Action, Observation


class ReactiveAgent:
    def reset(self) -> None:
        """Chamado no início de cada episódio. Não mantenha estado entre decisões."""

    def act(self, observation: Observation) -> Action:
        """Escolha uma ação usando somente a observação atual."""
        # TODO: defina regras determinísticas para as leituras de linha e distância.
        # Substitua a parada provisória pela decisão do agente.
        return Action.STOP
