# Autonomous Racing - Micro Machine Version

<p align="center">
  <img src="autonomous_racing/assets/banner.png" alt="Autonomous Racing — Gol azul, Opala amarelo e Fusca vermelho em uma pista sobre a escrivaninha" width="1000">
</p>

**Autonomous Racing** é um simulador de corrida em Python e Pygame para estudar agentes reativos em Inteligência Artificial. O desafio é completar uma volta seguindo a linha da pista e desviando de caixas. A cada decisão, o carro recebe apenas cinco leituras de linha e três distâncias até obstáculos.

Quando os cinco sensores de linha marcam zero, o carro pode ter saído da trajetória ou chegado a uma falha na pintura. Como decidir para onde virar? O [primeiro trabalho de Inteligência Artificial](TRABALHO.md) propõe comparar um agente que usa apenas a leitura atual com outro que guarda informações das decisões anteriores.

## Requisitos

- Python 3.10 ou superior
- Pygame 2.6.1 para a interface gráfica e a suíte completa de testes

Na raiz do projeto, crie um ambiente virtual e instale as dependências.

**Linux e macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Para executar corridas sem janela, basta a biblioteca padrão do Python.

## Como executar

### Jogo com menu em Pygame

```bash
python -m autonomous_racing --menu
```

Para a primeira volta, escolha o agente `simple` e o circuito `C1`. Pressione **Enter** para largar e **S** para ver os sensores em ação.

### Corrida manual

```bash
python -m autonomous_racing --agent manual --circuit circuits/C1.json
```

### Corrida com um agente

```bash
python -m autonomous_racing --agent simple --circuit circuits/C2.json
```

### Corrida no terminal

```bash
python -m autonomous_racing --headless --agent simple --circuit circuits/C1.json
```

Com os parâmetros padrão, a primeira linha do resultado mostra a volta completa em C1.

```text
C1 simple lap_complete steps=1693 time=28.217s progress=100.00%
```

## Controles

| Tecla | Função |
| --- | --- |
| Enter | Iniciar a corrida |
| ← e → | Virar à esquerda ou à direita no modo manual |
| Espaço | Manter o carro parado enquanto a tecla estiver pressionada no modo manual |
| P | Pausar ou retomar |
| S | Mostrar ou ocultar os sensores |
| R | Reiniciar a corrida |
| M | Voltar ao menu em sessões iniciadas com `--menu` |
| Esc | Encerrar a corrida |
| Tab | Alternar o foco entre os controles do seletor do agente simples antes da largada |

## Estrutura do projeto

```text
autonomous_racing/
├── __main__.py       # Comandos de execução
├── agents/           # Agentes simple, reflex e model
├── assets/           # Imagens do simulador e capa do projeto
├── circuit.py        # Leitura dos circuitos
├── contracts.py      # Tipos Observation e Action
├── environment.py    # Simulação de cada passo
├── evaluation.py     # Métricas e exportação em CSV
├── geometry.py       # Operações geométricas
├── render.py         # Desenho da corrida
├── sensors.py        # Leituras de linha e distância
└── ui/               # Interface gráfica
circuits/             # Pistas em JSON
tests/                # Testes automatizados
TRABALHO.md           # Enunciado, protocolo e critérios de avaliação
```

## Circuitos e regras da corrida

| Circuito | Desafio |
| --- | --- |
| C1 e C2 | Seguir uma linha contínua nas retas e curvas |
| C3 e C3-mirror | Atravessar lacunas na pintura e recuperar a linha na pista original e na espelhada |
| C4 | Desviar de caixas e voltar à trajetória |

Para validar a volta, o carro precisa passar pelos três portões em ordem e cruzar a chegada no sentido correto. Tocar uma caixa, sair da região navegável ou atingir o limite de passos encerra a tentativa. Perder a linha permite continuar a corrida.

## API do ambiente

O simulador chama `reset()` no início de cada episódio e `act(observation)` a cada passo. A classe [Observation](autonomous_racing/contracts.py) é imutável e contém dois campos.

- **`line`** reúne cinco leituras da esquerda para a direita. Os sensores ficam 9 unidades à frente do centro do carro, separados por 4 unidades. Cada sensor retorna `1` sobre a pintura e `0` fora dela.
- **`distances`** informa a distância até a primeira caixa em três direções, à esquerda (−45°), à frente (0°) e à direita (+45°). Os raios partem do centro do carro e alcançam 90 unidades. `None` indica ausência de retorno e `0` é uma distância válida.

Cada passo dura 1/60 de segundo. O método `act` deve retornar uma das quatro ações.

| Ação | Efeito |
| --- | --- |
| `Action.STRAIGHT` | Avança 1 unidade |
| `Action.LEFT` | Gira 3° à esquerda e avança 1 unidade |
| `Action.RIGHT` | Gira 3° à direita e avança 1 unidade |
| `Action.STOP` | Mantém a posição e a orientação por um passo |

## Como implementar os agentes

| Agente | Arquivo | Estratégia |
| --- | --- | --- |
| `simple` | [simple.py](autonomous_racing/agents/simple.py) | Segue a linha e ignora caixas. Serve de referência para a atividade. |
| `reflex` | [reactive.py](autonomous_racing/agents/reactive.py) | Escolhe uma ação por regras determinísticas usando apenas a observação atual. |
| `model` | [model_based.py](autonomous_racing/agents/model_based.py) | Atualiza uma estimativa do ambiente usando o estado anterior, a última ação e a nova observação. |

**Os agentes `reflex` e `model` começam parados.** As classes já estão registradas no simulador. Substitua o retorno provisório `Action.STOP` em cada uma e inicialize a memória de `ModelBasedAgent` em `reset()`.

Para testar uma decisão isolada, simule uma leitura com a linha no centro e uma caixa 32 unidades à frente.

```python
from autonomous_racing.agents.reactive import ReactiveAgent
from autonomous_racing.contracts import Action, Observation

agent = ReactiveAgent()
agent.reset()
obs = Observation((0, 0, 1, 0, 0), (None, 32.0, None))
assert isinstance(agent.act(obs), Action)
```

Esse teste verifica o tipo da ação. Acrescente sequências de observações aos seus testes para avaliar como cada agente reage a leituras repetidas, históricos diferentes e reinícios. Consulte as [restrições de implementação](TRABALHO.md#implementação) antes de alterar os agentes.

## Testes e avaliação

Execute a suíte de testes na raiz do projeto.

```bash
python -m unittest discover -s tests -v
```

### Comparação pareada

```bash
python -m autonomous_racing --headless --agent reflex model --circuit circuits/C3-mirror.json --seed 42 --episodes 3 --heading-offsets 0 3 -3 --max-steps 6000 --csv C3-mirror.csv
```

O comando gera seis registros, três por agente. A semente define a ordem dos desvios de orientação inicial. Em cada par, os dois agentes largam com o mesmo desvio. Enquanto ambos retornarem `STOP`, os seis episódios terminarão por limite de passos.

Para concluir o [protocolo da atividade](TRABALHO.md#protocolo), repita o comando para C1, C2, C3 e C4, alterando o arquivo JSON e o nome do CSV. Ao todo, são **15 pares e 30 episódios**. Cada execução sobrescreve o CSV de destino.

### Como interpretar os resultados

Compare as linhas com o mesmo `scenario`. Esse campo identifica o circuito, a assinatura do JSON, o desvio inicial e o limite de passos.

| Campos do CSV | Interpretação |
| --- | --- |
| `success`, `progress` | Uma volta válida recebe `1` e 100% de progresso. Em tentativas incompletas, o progresso corresponde ao último portão validado. |
| `steps`, `sim_time` | Passos executados e tempo simulado em segundos. |
| `termination_reason` | Motivo do fim da corrida, registrado como `lap_complete`, `collision`, `off_track`, `step_limit` ou `interrupted`. |
| `collisions`, `off_track` | Indicam se houve colisão ou saída de pista no episódio. |
| `line_losses`, `line_recoveries` | Uma leitura sem tinta inicia uma perda. Duas leituras consecutivas com tinta confirmam a recuperação. |
| `mean_recovery_time` | Tempo médio em segundos até confirmar a recuperação. Fica vazio quando não há recuperações. |

O resumo exclui interrupções e conta uma única vez as repetições determinísticas da mesma condição por agente. O progresso médio inclui falhas. O tempo médio de volta considera apenas sucessos.

A taxa de recuperação divide o total de recuperações pelo total de perdas, inclusive as que ficaram em aberto. O tempo médio de recuperação é ponderado pelo número de recuperações de cada episódio. Quando o denominador é zero, o resumo exibe `NA`.

## Licença

O código é distribuído sob a [licença Apache 2.0](LICENSE). Imagens e marcas têm condições próprias de uso e redistribuição.
