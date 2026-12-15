import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path

from . import GAME_NAME
from .agents.simple import SimpleAgent
from .circuit import Circuit
from .contracts import Action, Agent
from .environment import Config, Environment, StepResult
from .evaluation import EpisodeRecord, summarize, write_csv


class Episode:
    def __init__(self, env: Environment, agent: Agent | None, seed: int | None = None,
                 *, name=None, scenario=None):
        self.name = name or ("manual" if agent is None else type(agent).__name__)
        self.scenario = scenario or env.track.name
        self.seed = seed
        self.env = env
        self.agent = agent
        self.reset()

    def reset(self):
        self._record = None
        self.last_action = None
        self.observation = self.env.reset(self.seed)
        if self.agent is not None:
            self.agent.reset()

    def record(self) -> EpisodeRecord:
        """Share one immutable terminal record between presentation and export."""
        if self._record is None:
            self._record = EpisodeRecord.collect(self.name, self.scenario, self.seed,
                                                 self.env.result, self.env.tracker.events)
        return self._record

    def advance(self, manual: Action | None = None) -> StepResult:
        action = self.agent.act(self.observation) if self.agent is not None else manual
        result = self.env.step(action)
        self.last_action = action
        self.observation = result.observation
        return result


def conditions(path: Path, offsets: list[float], count: int, seed: int | None, limit: int):
    """Freeze scenario inputs before running either agent."""
    raw = path.read_bytes()
    source = json.loads(raw)
    digest = hashlib.sha256(raw).hexdigest()[:16]
    offsets = list(dict.fromkeys(offsets))
    if any(not -90 < offset < 90 for offset in offsets):
        raise ValueError("Desvio inicial deve estar entre -90 e 90 graus")
    if seed is not None:
        random.Random(seed).shuffle(offsets)
    for i in range(count):
        offset = offsets[i % len(offsets)]
        start = dict(source["start"])
        start["heading"] += math.radians(offset)
        key = f'{source["id"]}@{digest}/heading={offset}/limit={limit}'
        yield key, Circuit({**source, "start": start})


def describe(name, rows):
    summary = summarize(rows)
    values = []
    for key, value in summary.items():
        if isinstance(value, float):
            value = f"{value:.6f}"
        values.append(f"{key}={value if value is not None else 'NA'}")
    print(name, f"records={len(rows)}", *values)


def prepare_episode(agents, name, track, config, seed, scenario, rows):
    agent = None if name == "manual" else agents[name]()
    env = Environment(track, config)
    episode = Episode(env, agent, seed, name=name, scenario=scenario)

    def record():
        rows.append(episode.record())

    return episode, record


def menu_session(agents):
    from .ui.menu import run_menu

    def prepare(path, name):
        rows = []
        config = Config()
        scenario, track = next(conditions(path, [0.0], 1, None, config.max_steps))
        if track.name != path.stem:
            raise ValueError("Identificador diferente do arquivo")
        episode, record = prepare_episode(agents, name, track, config, None, scenario, rows)

        def finish():
            record()
            describe(name, rows)

        return episode, record, finish

    run_menu(agents, prepare)


def experiment(args, agents):
    config = Config(args.max_steps)
    rows = []
    for scenario, track in conditions(args.circuit, args.heading_offsets,
                                      args.episodes, args.seed, config.max_steps):
        for name in args.agent:
            episode, record = prepare_episode(agents, name, track, config, args.seed, scenario, rows)
            env = episode.env
            if args.headless:
                while not env.result.done:
                    episode.advance()
            else:
                from .render import run
                mode = name.upper()
                run(episode, mode, on_restart=record)
            record()
            if args.episodes == 1 and len(args.agent) == 1:
                for event in env.tracker.events:
                    duration = "" if event.duration is None else f" duration={event.duration:.3f}s"
                    print(f"{event.kind} step={event.step}{duration}")
            result = env.result
            print(f"{track.name} {name} {result.termination_reason} "
                  f"steps={result.steps} time={result.sim_time:.3f}s progress={result.progress:.2f}%")
    return rows


def main():
    parser = argparse.ArgumentParser(description=f"{GAME_NAME} · V3")
    parser.add_argument("--menu", action="store_true", help="Abrir o menu principal")
    parser.add_argument("--circuit", type=Path, default=Path("circuits/C1.json"))
    from .agents.reactive import ReactiveAgent
    from .agents.model_based import ModelBasedAgent
    agents = {"simple": SimpleAgent, "reflex": ReactiveAgent, "model": ModelBasedAgent}
    parser.add_argument("--agent", choices=("manual", *agents), nargs="+", default=["simple"])
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--max-steps", type=int, default=6000)
    parser.add_argument("--episodes", type=int, default=1)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--heading-offsets", type=float, nargs="+", default=[0.0],
                        help="Desvios de orientação inicial em graus")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    if args.menu:
        if len(sys.argv) != 2:
            parser.error("Use --menu separadamente das opções de corrida e avaliação.")
        menu_session(agents)
        return
    if len(set(args.agent)) != len(args.agent) or len(args.agent) > 2:
        parser.error("Selecione um agente ou dois agentes distintos.")
    if args.episodes < 1:
        parser.error("--episodes deve ser positivo.")
    if args.episodes > 1 or len(args.agent) > 1:
        args.headless = True
    if args.headless and "manual" in args.agent:
        parser.error("O controle manual exige a janela e um único episódio.")
    if args.csv and args.csv.resolve() == args.circuit.resolve():
        parser.error("O CSV não pode substituir o circuito.")
    try:
        rows = experiment(args, agents)
        if args.csv:
            write_csv(args.csv, rows)
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.error(str(error))
    for name in args.agent:
        selected = [row for row in rows if row.agent == name]
        groups = {}
        for row in selected:
            groups.setdefault(row.scenario, []).append(row)
        if len(groups) > 1:
            for scenario, group in groups.items():
                describe(f"{name} {scenario}", group)
        describe(name, selected)


if __name__ == "__main__":
    main()
