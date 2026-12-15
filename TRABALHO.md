# T1 de Inteligência Artificial | Agentes reativos

Como a memória afeta a condução quando os sensores mostram apenas parte da pista? Desenvolva duas políticas para completar uma volta, recuperar a linha e evitar caixas. Investigue também situações em que guardar informação não ajuda.

## Implementação

1. Complete `ReactiveAgent` em `reactive.py`. Use regras determinísticas que dependam apenas da observação atual.
2. Complete `ModelBasedAgent` em `model_based.py`. Explique o que o agente estima sobre o ambiente e como atualiza essa estimativa com o estado anterior, a ação executada e a nova percepção. Reinicie o estado em `reset`.
3. Acrescente testes com sequências sintéticas. Verifique ações válidas, repetição de observações, históricos distintos e reinício.

Edite apenas os dois arquivos em `autonomous_racing/agents/` e acrescente seus próprios testes. Não altere o baseline, os testes fornecidos, os contratos, os circuitos ou a simulação. Não consulte a identidade ou o mapa da pista, pose global, portões, trajetória nominal, métricas, relógio externo ou arquivos durante as decisões. Não use roteiros de comandos por pista, busca, planejamento, PID ou aprendizado de máquina. As duas políticas devem usar os mesmos sensores e ações.

## Protocolo

Execute o comando pareado do [README](README.md) em C1, C2, C3, C3-mirror e C4. Troque o arquivo de circuito e o nome do CSV em cada execução. Use semente 42, três episódios por agente, desvios 0°, +3° e −3° e limite de 6000 passos. São 15 pares e 30 episódios. C1 e C2 têm linha contínua. C3 e seu espelho têm lacunas. C4 tem caixas.

Compare conclusão, progresso, tempo de voltas válidas, colisões, saídas, perdas, taxa e tempo de recuperação. Registre também falhas e valores indefinidos. Não trate repetições idênticas como novas evidências. O baseline é um controle opcional.

## Perguntas para o relatório

1. O que cada variável de estado representa? Que hipótese de movimento sustenta sua atualização? Quando ela pode falhar?
2. Construa dois históricos com a mesma observação final completa, incluindo as três distâncias. O que muda nas decisões? Relacione o exemplo a C3 e ao espelho.
3. Em quais condições as duas arquiteturas tiveram resultados semelhantes ou diferentes? Use pares do CSV e explique como distinguiu uma perda de linha de uma saída da pista.
4. Analise uma falha ou limitação e proponha um teste que ajude a explicar sua causa.

## Entrega e avaliação

Entregue os dois arquivos de agentes, os testes autorais, os cinco CSVs e um relatório curto com comandos, versões, tabela de resultados e respostas. Não inclua o ambiente virtual nem redistribua a arte do jogo.

| Critério | Pontos |
|---|---:|
| Regras do agente simples, determinismo e uso correto da percepção | 2 |
| Modelo local, atualização, coerência das decisões e reinício | 3 |
| Testes de contrato, históricos e casos limites | 2 |
| Experimentos pareados reproduzíveis e interpretação das métricas | 2 |
| Discussão da ambiguidade, falhas e limites das conclusões | 1 |

A nota considera a qualidade das decisões, das evidências e da análise. Não se exige que o agente com memória vença em todos os circuitos.
