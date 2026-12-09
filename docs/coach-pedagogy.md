# Pedagogia do treinador: divisão do tempo por fase de rating

O treinador divide o tempo disponível entre cinco áreas: **tática e cálculo, finais, estratégia, aberturas e partidas modelo**. A divisão combina duas fontes:

1. **Fase de rating**: uma distribuição-base por faixa, sintetizada dos métodos de treinadores (abaixo).
2. **Forças e deficiências observadas**: onde o jogador perde pontos nas próprias partidas analisadas.

Implementação: `chessbuilder/coach_pedagogy.py`. API: `GET /api/coach/curriculum` (campos `profile`, `days[].blocks`, `sources`).

## Pesquisa: o que os métodos dizem

| Fonte | Princípio | Uso no produto |
|---|---|---|
| Dvoretsky e Yusupov, *Training for the Tournament Player*; *School of Future Champions* (vol. 1, *Secrets of Chess Training*) | O progresso parte da análise crítica das próprias partidas, que traça um retrato de forças e fraquezas e orienta o treino sistemático. Os clássicos são estudados como modelos. | O diagnóstico das partidas ajusta a divisão do tempo; há um bloco fixo de partidas modelo. |
| Dvoretsky, *posições de treino* | Posições jogadas até o fim contra o treinador ou um parceiro, e exercícios resolvidos em condições de torneio, com as variantes registradas antes de conferir a solução. | Método dos blocos de finais (jogar contra o motor) e de tática (registrar candidatos e variantes). |
| Dvoretsky, *Endgame Manual* | Um núcleo de posições teóricas indispensáveis, impresso em destaque (azul; cinza na 5ª edição), separado do material de aprofundamento. | Conteúdo dos blocos de finais a partir da faixa Construção. |
| Dvoretsky e Yusupov, *Secrets of Opening Preparation* | Abertura estudada pela compreensão dos planos e das estruturas resultantes, não pela memorização. | Método dos blocos de aberturas; peso de aberturas cresce só nas faixas altas. |
| Dvoretsky, pensamento profilático | Perguntar sempre o que o adversário quer fazer. | Método dos blocos de estratégia. |
| Yusupov, *Build Up / Boost Your Chess / Chess Evolution* | Três níveis (até ~1500, ~1800 e ~2100). Cada capítulo mistura tática, estratégia, finais, cálculo e aberturas, terminando com teste. | Justifica o currículo misto em todas as faixas e os cortes das faixas intermediárias. |
| Botvinnik | Anotar as próprias partidas e submetê-las à crítica de outros. | Bloco de partidas modelo nas faixas altas inclui anotar as próprias partidas. |
| Capablanca, *Chess Fundamentals* | Começar pelos finais elementares, que ensinam o valor e a coordenação das peças. | 20% de finais já na faixa Fundamentos. |
| Kotov, *Think Like a Grandmaster* | Lances candidatos e árvore de variantes calculada uma vez. | Método de cálculo a partir da faixa Consolidação. |
| Aagaard, *Grandmaster Preparation* | Treino de cálculo em posições difíceis com tempo de torneio. | Atividades de tática nas faixas Aperfeiçoamento e Maestria. |
| Heisman, *safety check* | Antes de cada lance, verificar xeques, capturas e ameaças. | Rotina da faixa Fundamentos. |
| Charness, Tuffiash, Krampe, Reingold e Vasyukova (2005), *Applied Cognitive Psychology* 19 | Horas de estudo sério individual predizem o rating melhor que aulas formais ou partidas de torneio (Burgoyne et al., 2019, reanalisaram os mesmos dados). | Blocos dirigidos com objetivo explícito, não "jogar mais". |
| Smith e Tikkanen, *The Woodpecker Method* | Repetição de um conjunto de posições táticas em ciclos cada vez mais rápidos. | Dias de revisão espaçada no bloco de tática (já existente). |

Nenhuma dessas fontes publica percentuais de tempo por faixa de rating. **Os percentuais abaixo são uma heurística do produto** que traduz o consenso das fontes: a tática domina no início e cede espaço gradualmente para estratégia, finais teóricos e, por fim, preparação de aberturas.

## Faixas e distribuição-base

As faixas usam o rating da plataforma (Lichess e Chess.com têm escalas diferentes da FIDE). O jogador pode informar o próprio rating para sobrepor a detecção.

| Faixa | Rating | Tática | Finais | Estratégia | Aberturas | Modelo | Nível dos exercícios |
|---|---|---|---|---|---|---|---|
| Fundamentos | < 1200 | 45% | 20% | 10% | 5% | 20% | iniciante |
| Construção | 1200–1599 | 40% | 20% | 15% | 10% | 15% | intermediário |
| Consolidação | 1600–1999 | 30% | 20% | 20% | 15% | 15% | intermediário |
| Aperfeiçoamento | 2000–2299 | 25% | 20% | 20% | 20% | 15% | avançado |
| Maestria | ≥ 2300 | 20% | 15% | 20% | 30% | 15% | mestre |

O rating vem, nesta ordem: do valor informado nas preferências; da mediana do rating do jogador nas partidas recentes do recorte; do nível de estudo escolhido (sem partidas).

## Ajuste por forças e deficiências

Cada lance analisado do jogador é atribuído à área de estudo que teria evitado o erro:

- fase de final → **finais**;
- motivo tático perdido ou concedido (`missed`/`allowed`) → **tática**; motivo tático aproveitado sem erro crítico também conta como lance de tática (é o denominador dos acertos);
- abertura sem motivo tático → **aberturas**;
- meio-jogo sem motivo tático → **estratégia**.

"Estratégia" é, portanto, o resíduo de meio-jogo sem testemunha tática do motor. Pode incluir táticas que a varredura não detectou.

Para erros críticos (perda ≥ 5 pontos percentuais de expectativa), soma-se a perda por área (`loss_share`). Partidas modelo não são diagnosticáveis e mantêm a cota-base.

```
peso = 0,5 × min(1, partidas analisadas / 20)     (0 se houver menos de 8 erros críticos)
cota(d) = (1 − peso) × base(d) + peso × base_diagnosticável × loss_share(d)
```

O resultado é normalizado com limites por área: no mínimo **metade** da base (manutenção das forças) e no máximo **o dobro** (foco nas deficiências sem abandonar o currículo). Assim a fase de rating sempre decide pelo menos metade da distribuição, como Dvoretsky e Yusupov combinavam correção de fraquezas com um programa geral.

Uma área é marcada como **deficiência** quando recebe ≥ 1,25× a parcela de perda esperada pela base (com ≥ 3 erros). É marcada como **ponto forte** quando recebe ≤ 0,75× (com ≥ 24 lances observados).

Cada bloco também recebe um foco concreto quando há evidência: o tema tático prioritário, o tema de final, o tema posicional, ou a abertura (nome e cor) em que o jogador mais perde pontos.

## Agendamento

- O tempo de cada dia vem da disponibilidade (mesmo tempo diário ou por dia da semana; 0 = descanso).
- Blocos têm no mínimo 10 minutos; um dia comporta `minutos ÷ 10` áreas (até 5).
- A cada dia escolhem-se as áreas mais atrasadas em relação à meta, e os minutos são divididos em unidades de 5 (a sobra vai para o maior bloco).
- As metas correm em ciclos fixos de 4 semanas. Dias curtos, com um só bloco, giram por todas as áreas na proporção certa. A previsão de um dia não muda conforme o dia em que é consultada.
- As metas são tempo planejado, não dívida. Faltar um dia não acumula exercícios.
- Ordem no dia: tática primeiro (cálculo com a mente descansada), depois finais, estratégia, aberturas e partidas modelo.
- Só o bloco de tática gera uma sessão de exercícios do treinador (`/api/coach/curriculum/start`), com o tempo desse bloco. Os demais blocos levam às seções Finais, Aberturas e Partidas modelo.

## Limitações

- Os percentuais e limiares são heurísticas, não resultados validados experimentalmente.
- A atribuição de erros por área depende da cobertura da análise do motor e das testemunhas táticas.
- A mediana de rating mistura plataformas quando o recorte inclui contas de sistemas diferentes.
