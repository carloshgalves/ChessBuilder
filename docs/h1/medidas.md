# H1 · Evidência e uso da metodologia

[Matriz](../h1.md) · [H0](../auditoria-h0.md) · [H0.1](../h0-1.md)

## Controle da integração

Aprovação explícita do proprietário no pedido desta etapa. Não havia parecer formal registrado nas duas PRs no GitHub. Cada merge preservou os commits e exigiu o SHA da ponta conferida.

| PR | Base e commits | CI confirmado | Resultado |
| --- | --- | --- | --- |
| [#88](https://github.com/carloshgalves/ChessBuilder/pull/88) | main em 0a73049 → 5f68be6 | [sucesso em 5f68be6](https://github.com/carloshgalves/ChessBuilder/actions/runs/49927768478) | 4d60cac, árvore igual à ponta |
| [#89](https://github.com/carloshgalves/ChessBuilder/pull/89) | audit/h0-baseline em 5f68be6, redirecionada para main em 4d60cac. Apenas 911e08b e ca79d79 | [sucesso em ca79d79](https://github.com/carloshgalves/ChessBuilder/actions/runs/49950227728) | d2e9257, pais 4d60cac e ca79d79 |

A troca da base não iniciou outro CI. O resultado de git merge-tree, a árvore testada e a integrada coincidiram em 628d4c1. Nenhuma diferença em chessbuilder, frontend ou pyproject.toml desde 0a73049. Worktree nova a partir de d2e9257, sem importar alterações da branch local de treino.

## Revalidação em d2e9257

Python 3.13.5 em Linux, diretórios descartáveis, histórico e sincronização automáticos desativados. Consultas diretas aos módulos, sem conta real, servidor interativo ou nova execução de navegador na exploração. Comandos abaixo reproduzem os dois subconjuntos existentes em Bash, usando o Python do ambiente com dependências do projeto.

```bash
export CHESSBUILDER_AUTO_HISTORY=0 CHESSBUILDER_AUTO_SYNC=0
export CHESSBUILDER_DATA_DIR="$(mktemp -d)"
python -m pytest -q tests/test_{importer,auto_sync,my_profile,tournaments,historical_events,event_seed,dashboard,review,analysis_integrity,coach*,repetition,harness*}.py
export CHESSBUILDER_DATA_DIR="$(mktemp -d)"
python -m pytest -q tests/test_{functional_consolidation,training,training_goals,explore,integrated_training_workflows}.py
```

D e L passaram com 105 e 23 testes em 13,00 e 4,08 s reportados pelo pytest. Um aviso de depreciação do TestClient com httpx em D. Os 128 incluem 22 da infraestrutura. Os tempos abaixo incluem iniciar o processo. Não equivalem a tempos de resposta do produto.

| Observação dirigida | Instrumento e resultado | Limite |
| --- | --- | --- |
| O · A1 | importer.sync e httpx.MockTransport devolvendo 404 em todas as consultas para nome sintético. Duas exceções HTTP, duas contas com cursor nulo, uma por fonte | Confirma efeito no banco. Os 502 e a exposição no seletor foram vistos em H0 |
| O · A4, B1 | importer.parse/store sobre P1 de Aluno retornou True e depois False. played_at em 01/12/2026 00h UTC virou 30/11 às 21h em São Paulo | Library.tsx recorta o dia e Review.tsx converte o instante. Não houve nova aferição visual |
| O · C1 | tournaments.create, my_profile.create_calendar e tournaments.update. Nova conexão mostrou fim 04 no torneio, 03 na agenda e nota mantida | Divergência antes mesmo de reiniciar. Reinício observado em H0 |
| O · F1 | event_seed.install e events.detail em Candidates1950. A estatística instalada dá 19,5/32 e 18,5/32. Leitura independente dos cabeçalhos com python-chess e soma por Site e jogador deram 90 + 14 e os placares da [tabela F1](dados.md#f--estudar-uma-edição-sem-misturar-fases) | Uma edição. Publicação e cache precisam de teste além do agregador |
| O · M3 | review.summarize com melhor 0 cp e jogados 0, −25 e mate −1 nas pretas deu ACPL 12,5 e analysed 3. Review.tsx exibe ambos juntos | Entrada simulada. Confirma a ambiguidade do denominador, sem alegar erro na média |
| O · R2 | Reexecução legal do PGN com python-chess nos meios-lances 5, 6 e 7 confirmou as três FENs e mate somente em 7 | Sem validar a revelação na tela |
| X · R3 | explorer.explore sobre os PGNs da jornada com 3.c4 nas duas transposições e 3.exd6 no terceiro. Duas partidas na convergência, uma com en passant legal e zero ao retirar o direito | Consulta direta sobre três PGNs sintéticos |

Na base O, integridade ok e nenhuma referência inválida, apesar das divergências de negócio. As sondagens O/X cobriram diretamente partes de **8/25** critérios (A1, A4, B1, C1, F1, M3, R2, R3). Essa contagem exclui testes preexistentes e imagens para não somar provas heterogêneas. Não há aceite integral. Para T1–T5 consultar em especial [treinador](../../tests/test_coach.py), [currículo](../../tests/test_coach_curriculum.py), [transferência](../../tests/test_coach_longitudinal.py) e [repetição](../../tests/test_repetition.py). Há provas de componentes, nenhum estudo longitudinal com jogadores nesta etapa.

## Telemetria por tarefa

A classificação de [flow.py](../../.harness/flow.py) usou o catálogo local de codex debug models. Os pacotes de [dispatch.py](../../.harness/dispatch.py) foram conferidos antes da execução em sessões novas, sem histórico ou ferramentas. T selecionou retention, pedagogy, coach e curriculum. I usou competition, architecture, runtime, identity e calendar. V usou review, design e replay. U e W receberam imagens e critérios neutros. Q recebeu só o recorte de contrato, P recebeu o protocolo delimitado. Cada avaliador tinha seu guia, sem justificativa do autor.

Cada linha cognitiva corresponde a um envio a uma sessão. Os prefixos públicos são de pacotes, sem IDs de sessão. Sol = gpt-6.2-sol, Terra = gpt-6.1-terra, Astra = gpt-6.3-astra. Esforço medium nas nove consultas. Entrada em cache zero em cada uma. Raciocínio já incluído na saída. D0 executado por scripts sem chamada de modelo própria.

| Tarefa · pacote | Papel, nível e modelo | Destino e resultado | ms | Entrada | Saída | Raciocínio |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| D | executor D0 | E1–E6 e infraestrutura, 105 passaram | 13919 | — | — | — |
| L | executor D0 | E5–E7, 23 passaram | 5336 | — | — | — |
| O | executor D0 | observações acima, defeitos A–D confirmados | 1234 | — | — | — |
| X | executor D0 | R3, quatro consultas sobre três partidas | 986 | — | — | — |
| T · b86a558c | Analista D3 Sol | T1–T5 → protocolo P e parecer de ciclo parcial | 12851 | 18154 | 444 | 155 |
| I · 02377f76 | Arquiteto D4 Astra | A/C → contrato de persistência para Q | 14700 | 14307 | 369 | 7 |
| V · ddd70f49 | Designer UX D2 Sol | R1–R2 → visibilidade, foco e revelação | 17584 | 20646 | 584 | 251 |
| U · c703d28f | Usuário simulado D2 Terra | R1 → atrito visual no celular, sem teste de toque | 9770 | 13364 | 330 | 102 |
| Q · 56a40dcf | QA D4 Astra | A3/C2 → faltavam identidade após retomada e vínculo após rejeição | 11242 | 12039 | 318 | 18 |
| W · 945b3117 | QA D2 Sol | R1 → separar posição terminal de avanço disponível | 13089 | 16396 | 448 | 139 |
| P/1 · 1f485b2d | QA D3 Sol | P-A → faltavam controle de dicas em inéditos e critério para hipótese rival | 18672 | 14143 | 755 | 349 |
| P/2 · 6fb5f293 | Analista D4 Astra | P-A → corrigiu ambos os pontos após escalada por falha | 11151 | 16578 | 306 | 0 |
| P/3 · fe0baf55 | QA D4 Astra | P-A → novo avaliador confirmou o recorte corrigido | 12557 | 12214 | 391 | 12 |

**Qualidade.** Quatro primeiras avaliações com apontamentos em quatro (Q, U, W, P/1). Duas sobre imagens históricas e duas sobre especificações. Nenhuma das duas especificações passou de primeira. Um ciclo automático de correção e reavaliação aprovado pelo QA no recorte P, sem aceite de produto. Em Q a síntese incorporou a comparação de IDs e uma segunda edição válida, pendentes de prova em H2. U e W foram conciliados com as [imagens](../h0/06-mobile.png) e o [modo foco](../h0/36-focus-mobile.png). A primeira imagem mostra o fim da partida. Não é possível concluir se o avanço funcionaria no mesmo ponto. Não houve avaliação interativa nem teste com enxadristas.

**Consumo.** O operador conciliou nas nove sessões uso da CLI, modelo registrado e esforço do contexto com measure.py. Foram 137.841 tokens de entrada sem cache e 3.945 de saída, dos quais 1.033 de raciocínio, total 141.786. Zero compactações ou uso de ferramentas nas consultas. Duração somada de 121,616 s, janela entre primeira abertura e último registro de 175,605 s incluindo intervalos e sobreposições. O livro privado validado com measure.py --events contém 9 envios, 9 execuções, 4 operações D0 (21,475 s), 4 pareceres com achados, 1 escalada e 1 retrabalho automático. Uma prévia de P sem avaliação independente foi bloqueada antes de consumir modelo. O operador explicitou o campo e conferiu novamente. Sem nova intervenção do proprietário, reabertura ou regressão registrada. Correções editoriais na síntese não são novas execuções.

**Sessão principal.** Astra high (gpt-6.3-astra), sessão do operador sem classificação própria no roteador, contexto compartilhado de integração, análise dos dados, síntese e redação. Entre o registro anterior à leitura da base integrada às 01h46min51,577 UTC e o corte de 01h56min41,854 UTC de 17/12, 25 registros somaram 2.040.424 tokens, com 2.022.087 de entrada (1.944.342 em cache e 77.745 sem cache) e 18.337 de saída (539 de raciocínio). Janela de 590,277 s. Até esse corte, desde o início da sessão, os canais de medida coincidiram, sem compactação, com 6 menções repetidas em 29 detectadas pela heurística de leitura. O recorte exclui a finalização desta telemetria, publicação e CI. A coordenação não é isolável. Somando o recorte principal e as consultas independentes, 2.182.210 tokens observados. O contexto principal domina a entrada, inclusive por saídas extensas de inspeção. Reduzir essas leituras é uma oportunidade concreta. Sem denominador de jornadas aceitas, custo por aceite indisponível.

## Limites da H0.1 e próxima comparação

- Despacho multidisciplinar parcial. As passagens entre áreas e a conciliação foram manuais. Somente P fez retorno automático ao autor e novo QA.
- O dispatcher não opera a aplicação interativamente. Usar os instrumentos existentes de H2 para toque, teclado, reinício e inspeção da interface.
- Os eventos não carregam jornada e versão de ponta a ponta. A tabela associa tarefas e critérios manualmente. Não publicar entradas, transcrições ou IDs privados.
- Ainda falta comparar qualidade e consumo em trabalho equivalente. Na próxima tarefa comparável fixar revisão, critérios e dados, variar um fator e medir aprovação inicial, omissões, correções, regressões, tempo e entrada com e sem cache por entrega aceita. P mudou artefato e dificuldade. Os resultados não permitem atribuir vantagem ao modelo nem estimar economia em relação a H0. Nenhuma extensão de infraestrutura proposta nesta etapa.
