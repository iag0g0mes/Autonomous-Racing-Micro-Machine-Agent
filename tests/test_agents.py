import unittest

from autonomous_racing.__main__ import Episode
from autonomous_racing.agents.simple import SimpleAgent
from autonomous_racing.circuit import Circuit
from autonomous_racing.contracts import Action, Observation
from autonomous_racing.environment import Config, Environment


class AgentTests(unittest.TestCase):
    def test_memoryless(self):
        agent = SimpleAgent()
        for i, action in [(0, Action.LEFT), (4, Action.RIGHT)]:
            self.assertEqual(agent.act(Observation(tuple(int(j == i) for j in range(5)))), action)
            self.assertEqual(agent.act(Observation((0, 0, 0, 0, 0))), Action.STRAIGHT)

    def test_contract(self):
        calls = []

        class Spy:
            def reset(self):
                calls.append("reset")

            def act(self, obs):
                calls.append(obs)
                return Action.STOP

        episode = Episode(Environment(Circuit.load("circuits/C1.json")), Spy())
        episode.advance()
        episode.reset()
        self.assertEqual(calls, ["reset", Observation((0, 0, 1, 0, 0)), "reset"])

    def test_lap_last_step(self):
        env = Environment(Circuit.load("circuits/C1.json"), Config(1693))
        episode = Episode(env, SimpleAgent())
        while not env.result.done:
            self.assertTrue(any(episode.observation.line))
            episode.advance()
        self.assertTrue(env.result.success)
        self.assertEqual(env.result.progress, 100)
        self.assertEqual(env.result.steps, 1693)
        self.assertEqual(env.snapshot().passed, 3)
        episode.reset()
        self.assertEqual(env.snapshot().passed, 0)
