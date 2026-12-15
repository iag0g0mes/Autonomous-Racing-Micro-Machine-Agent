# Autonomous Racing - Micro Machine Version

Primeiro trabalho de Inteligência Artificial. Leia o [enunciado e a rubrica](TRABALHO.md). Seu objetivo é controlar um carro usando somente as leituras locais.

## Instalação

Extraia o ZIP e abra um terminal na pasta que contém este README. Use Python 3.10 ou superior com suporte a ambientes virtuais. Em Linux ou macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

No PowerShell, crie o ambiente com `py -3 -m venv .venv` e ative com `.venv\Scripts\Activate.ps1`. Execute a mesma instalação com pip. Pygame 2.6.1 é necessário para a janela e a suíte completa. A execução headless usa apenas a biblioteca padrão.

## Primeira volta

Execute um comando de cada vez, sempre na raiz da distribuição.

```bash
python -m autonomous_racing --menu
python -m autonomous_racing --agent manual --circuit circuits/C1.json
python -m autonomous_racing --agent simple --circuit circuits/C2.json
python -m autonomous_racing --agent reflex --circuit circuits/C3.json
python -m autonomous_racing --agent model --circuit circuits/C4.json
```

Enter inicia. Use as setas esquerda e direita para virar e segure Espaço para parar no modo manual. P pausa, S alterna a visualização dos sensores, R reinicia e Esc encerra a corrida. M volta ao menu em sessões abertas com `--menu`. No seletor do agente simples, Tab muda o foco entre os controles. Escolha a política antes da largada.

| Identificador | Arquivo em autonomous_racing/agents/ | Papel |
|---|---|---|
| simple | simple.py | Baseline da V1. Segue a linha, ignora obstáculos e não guarda histórico. |
| reflex | reactive.py | Sua classe ReactiveAgent |
| model | model_based.py | Sua classe ModelBasedAgent |

**Os dois exercícios começam parados.** O retorno provisório `Action.STOP` permite testar a integração. Substitua os TODOs. As classes já estão registradas e devem ser instanciáveis sem argumentos.

## Organização e contrato

Em `autonomous_racing/`, consulte `contracts.py` para os tipos, `environment.py` para o passo da simulação, `circuit.py` e `geometry.py` para a pista, `sensors.py` para as leituras, `evaluation.py` para as métricas e `__main__.py` para a execução. A interface está em `render.py` e `ui/`. As imagens ficam em `assets/`. Os circuitos estão em `circuits/` e os testes em `tests/`.

O simulador chama `reset(self) -> None` no início de cada episódio e `act(self, observation: Observation) -> Action` uma vez por passo. A observação imutável contém somente dois campos.

* `line` é uma tupla de cinco inteiros, da esquerda para a direita do veículo. Os pontos ficam 9 unidades à frente do centro, separados por 4 unidades. Cada 1 indica tinta. Cinco zeros não distinguem uma lacuna de um afastamento da linha.
* `distances` contém três distâncias em unidades de pista. Os raios partem do centro a −45°, 0° e +45°. Cada um informa a primeira interseção com uma caixa até 90 unidades, inclusive. `None` significa ausência de retorno. Zero é uma distância válida.

Exemplo de teste em Python:

```python
from autonomous_racing.agents.reactive import ReactiveAgent
from autonomous_racing.contracts import Action, Observation

agent = ReactiveAgent()
agent.reset()
obs = Observation((0, 0, 1, 0, 0), (None, 32.0, None))
assert isinstance(agent.act(obs), Action)
```

Cada passo dura 1/60 s. `Action.STRAIGHT` avança 1 unidade. `Action.LEFT` e `Action.RIGHT` giram 3° para o lado indicado antes de avançar 1 unidade. `Action.STOP` mantém a pose e consome um passo.

## Testes e avaliação sem janela

```bash
python -m unittest discover -s tests -v
python -m autonomous_racing --headless --agent simple --circuit circuits/C1.json
python -m autonomous_racing --headless --agent reflex model --circuit circuits/C3-mirror.json --seed 42 --episodes 3 --heading-offsets 0 3 -3 --max-steps 6000 --csv pares.csv
```

A CLI aceita um agente ou dois distintos. Mais de um agente ou episódio ativa o modo sem janela. O modo manual exige uma única corrida gráfica. O comando de comparação grava seis linhas de dados. Cada par recebe a mesma orientação inicial. A semente embaralha a ordem dos desvios em graus. Ao esgotar os desvios, a lista é reutilizada. Repetições determinísticas da mesma condição contam uma vez no resumo por agente. Use nomes diferentes para os CSVs, pois uma nova execução sobrescreve o destino.

## Como interpretar o CSV

Cada linha representa um episódio. `agent`, `scenario` e `seed` identificam o agente, a condição e a semente. A condição inclui a pista, a assinatura do JSON, o desvio inicial e o limite de passos. Compare os agentes pelo mesmo `scenario`.

* `success` vale 1 na volta válida. Passe pelos três portões em ordem e cruze a chegada no sentido correto. `progress` é a porcentagem nominal até o último portão validado, com 100% na chegada. `steps` e `sim_time` contam passos e segundos simulados.
* `termination_reason` registra `lap_complete`, `collision`, `off_track`, `step_limit` ou `interrupted`. Tocar uma caixa ou sair da região navegável com o disco encerra a tentativa. `collisions` e `off_track` são indicadores por episódio. A perda da linha por si só não encerra a corrida.
* `line_losses` conta perdas iniciadas na primeira leitura sem tinta após um passo. Duas leituras consecutivas com tinta confirmam uma recuperação em `line_recoveries`. Um sinal isolado não fecha a perda. `mean_recovery_time` mede, em segundos, da perda à confirmação e fica vazio quando não houve recuperação.

No resumo, use os episódios avaliados, excluindo interrupções, como denominador das taxas de conclusão, colisão e saída. O progresso médio inclui falhas. O tempo médio de volta só inclui sucessos. A taxa de recuperação divide a soma das recuperações pela soma das perdas, inclusive as abertas. A média de recuperação pondera cada episódio pelo número de recuperações. Sem denominador, o resumo mostra `NA`.

O código está sob a [Apache 2.0](LICENSE). Imagens e marcas têm condições próprias. Não presuma autorização para redistribuí-las.
