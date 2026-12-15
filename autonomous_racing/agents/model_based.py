"""T1. Agente reativo baseado em modelo, registrado como model."""
from ..contracts import Action, Observation


class ModelBasedAgent:
    def reset(self) -> None:
        """Inicialize o estado local antes de cada episódio."""
        # TODO: defina quais informações não observadas você pretende estimar.

    def act(self, observation: Observation) -> Action:
        """Atualize o estado interno e escolha uma ação."""
        # TODO: relacione a percepção atual, o estado anterior e a ação executada.
        # TODO: registre a decisão necessária ao próximo passo.
        return Action.STOP
