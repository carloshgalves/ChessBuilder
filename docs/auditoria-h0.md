# ChessBuilder · Auditoria funcional H0

**16 de dezembro de 2026 · [main em 0a73049](https://github.com/carloshgalves/ChessBuilder/commit/0a730495e4d90f851021802ca0ff0d45602ab8b6) · H1 pendente**

A plataforma já fecha um ciclo útil de estudo. Importei uma derrota de pretas, analisei com Stockfish, localizei o erro que permitiu mate, joguei a defesa e o mate em exercícios distintos e repeti a defesa em uma coleção. O progresso sobreviveu ao reinício da API na amostra verificada. Há impedimentos para uma demonstração confiável com dados reais. Contas inexistentes entram no perfil, datas divergem e a classificação de 1950 mistura duas competições.

**Retomada.** Partir da versão integrada mais recente, conferir a diferença para esta referência e separar o trabalho local descrito abaixo. Em H1, converter primeiro os casos A–D em critérios de aceitação ligados às issues existentes. Nenhuma correção de produto ou mudança de teste faz parte de H0.

## Inventário e conciliação com o backlog

Cada estado vale para o recorte descrito. “Funcional e verificada” exige ação com resultado conferido. “Parcialmente funcional” indica uma parte demonstrada com lacunas. “Defeituosa” indica falha reproduzida. As referências são às [issues do repositório](https://github.com/carloshgalves/ChessBuilder/issues). Os números Q1–Q12 correspondem a #64–#74 e #79.

| Jornada | Estado | Evidência e limite | Issues abertas |
|---|---|---|---|
| J01 · Importação PGN local | Funcional e verificada | Um PGN válido, reenvio com zero novas e uma existente. SAN ilegal rejeitada sem partida parcial. Segundo PGN válido com 24 meios-lances. | #2 |
| J02 · Sincronização online | Defeituosa | Duas falhas de descoberta persistiram como contas. Sincronização positiva de contas reais não homologada. Caso A. | #2, #38, #79 |
| J03 · Biblioteca pessoal e datas | Defeituosa | Filtragem por data encontra a partida em dia diferente da revisão. Caso B. | #4, #64 |
| J04 · Fila individual e análise | Funcional e verificada | Motor real, fila, atualização manual, 7/7, persistência. Cancelamento, retomada sob falha e análise de acervo em lote continuam pendentes. | #3, #36, #45, #65 |
| J05 · Revisão e momentos críticos | Parcialmente funcional | SAN, último lance, seleção do erro, retorno ao início, próximo crítico e modo foco. A variante já aparece ao abrir o erro. Falta demonstrar nova tentativa sem resposta revelada. Caso E. | #4, #41, #43, #57, #64, #66 |
| J06 · Estatísticas e resumo | Parcialmente funcional | O painel excluiu a miniatura de 7 meios-lances como anunciado. Com a segunda partida contou 1 vitória de pretas, rating 1600. Resumo com denominador ambíguo. Caso D. | #5, #65 |
| J07 · Explorador pessoal | Funcional e verificada | FEN inicial, 2 partidas únicas, 1.e4 em 100%, uma vitória por cor. Posição após transposição e en passant legal ficam para H1. | #67 |
| J08 · Aberturas | Parcialmente funcional | 22 famílias exibidas. Caro-Kann, 1.e4 c6 2.d4 d5 3.e5, oferta de 3...Bf5 e 3...c5, gravação do PGN no repertório de pretas. Sem revisão teórica integral. Caso F. | #10, #73, #74 |
| J09 · Biblioteca histórica | Defeituosa | Instalação local de uma edição, classificação, lista, revisão e retorno à mesma aba. Mistura de fases no caso C. Carreiras completas não provisionadas. | #12, #55, #68 |
| J10 · Livros | Parcialmente funcional | FEN, revisão, solução de autor, aprovação, treino, dois downloads e reimportação PGN. PDF de texto digital com 1 página e 1 FEN extraída. Digitalização, OCR e lote longo pendentes. | #13, #47, #62, #69 |
| J11 · Exercícios pessoais | Funcional e verificada | Gerar duas vezes deu 2 e 0 novos. Duas soluções aceitas e recuperadas. O relato de ausência de exercícios não se reproduziu nesta amostra. Faltam casos de inelegibilidade e retomada. | #6, #7, #70 |
| J12 · Finais | Parcialmente funcional | Rei e dama contra rei, Syzygy local, 1.Qd7 Kg8 e “Qd7: Ganha”. Tentativa aberta. Não aferi a ordem temporal do aviso, promoção ou fronteira dos 50 lances. | #9, #72 |
| J13 · Perfil | Parcialmente funcional | Salvei ID FIDE sintético e recuperei-o. CBX oferece entrada manual. Lichess e Chess.com começaram sem contas. Sem consulta oficial de rating pessoal. | #79 |
| J14 · Série histórica oficial FIDE por período | Não implementada | O perfil oferece link externo e atualização de rating corrente. Perfil e histórico local do Chess-Results não fornecem a série oficial paginada solicitada. | #71, #79 |
| J15 · Torneios e Chess-Results | Parcialmente funcional | Cadastro local, empate de 0,5 ponto, importação pública de 95 participantes, ficha e seleção local preservadas. Atualização com mudança de número inicial não testada. | #16, #60, #71 |
| J16 · Calendário | Defeituosa | Vincular, marcar inscrito e filtrar funcionaram. Alteração de data no cadastro não refletida. Rolagem lateral com título longo. Caso B. | #79 |
| J17 · Persistência local | Funcional e verificada | Reinício limpo de Uvicorn, mesmo SQLite, nova leitura no navegador. Tema preservado ao recarregar. Sem teste de queda abrupta, restauração ou migração de base pessoal. | #1, #70, #71, #79 |
| J18 · Repetição | Parcialmente funcional | Coleção recente de 1 posição, novo ciclo e 3...g6 aceito. Histórico entre ciclos e vencimento de revisão não aferidos. | #11 |
| J19 · Treinador, modelos e objetivos | Parcialmente funcional | Agenda e modelo abertos, meta FIDE rápida de 1600 a 1900 persistiu no reload. Testes de currículo na main passaram. Há falha distinta na cópia local. | #8, #53 |
| J20 · Adversários | Parcialmente funcional | Partida local, relógio, 1.e4 e6 e retorno da vez ao usuário. Força real e calibração ficam fora desse ensaio. | #15, #51 |
| J21 · Contas com histórico pessoal real e homologação federativa | Não verificável no ambiente | Não havia conta de teste com histórico de referência, vínculo e ratings validados. Não usei o perfil pessoal existente. | #38, #71, #79 |

**Cobertura H0.** 20 recortes exercitados ou inspecionados e um sem referência externa validada. A unidade é a linha da tabela, com escopos diferentes. Evitar uma porcentagem global de qualidade. O inventário de H1 deve separar percursos positivos, negativos e validação de domínio.

## Problemas fundamentais em ordem de ação

Prioridade de auditoria independente da etiqueta da issue. Alta indica dado enganoso ou persistido incorretamente. Média indica perda de clareza ou de usabilidade. Não constatei perda de dados pessoais. As causas abaixo apontam para a implementação examinada.

### A · Alta · Cadastro de contas após falha

Em Importar, sincronizar um nome de teste inexistente em cada plataforma. Em H0, as duas fontes devolveram 404, a API local respondeu 502 duas vezes e a página exibiu detalhes HTTP em inglês. Recarregar mostrou duas contas aguardando consulta, mesmo com a sincronização automática desligada. SQLite continha uma linha por origem, ambas sem cursor. O seletor de objetivos já oferecia o nome inválido.

`chessbuilder/importer.py` chama `account_id` no início de `sync_unlocked`. A inserção é confirmada antes da validação externa. `auto_sync.py` lê essas linhas. Separar 404 definitivo de indisponibilidade temporária e preservar uma conta válida se a atualização falhar. Não apagar contas antigas por inferência.

### B · Alta · Datas incoerentes em dois fluxos

1. Importar P1 abaixo no fuso de São Paulo. Na biblioteca, De e Até em 01/12/2026 retornam P1. Em 30/11 não há resultado. A [revisão](h0/04-critical.png) informa 30/11 às 21h. `importer.game_date` cria meia-noite UTC quando falta hora. `Library.tsx` recorta a string e `Review.tsx` converte para hora local. Preservar a precisão de uma data civil sem inventar horário.
2. Criar “Aberto H0” de 01 a 03/02/2027, vincular no Calendário como inscrito, editar o fim em Torneios para 04/02 e retornar à agenda. A [agenda](h0/28-cal-mobile.png) continua em 03/02 após reinício. O cadastro mostra 04/02. `TournamentCalendar.tsx` copia os campos e `tournaments.update` só atualiza a tabela de torneios. Definir vínculo com atualização ou cópia explicitamente independente, com indicação de divergência. Não sobrescrever anotações pessoais.

### C · Alta · Classificação de Candidatos 1950

História → Torneio de Candidatos → 1950. A [classificação](h0/20-history.png) atribui 19,5/32 a Bronstein e 18,5/32 a Boleslavsky. A primeira partida da rodada 1 aberta pela lista é do desempate. Contagem dos cabeçalhos PGN no SQLite encontrou 90 registros de Budapeste e 14 de Moscou. A [tabela do torneio](https://www.chesstoteles.com/en/tournaments/1950/candidates-tournament/index.html) registra 12/18 para ambos. O [desempate de Moscou](https://www.olimpbase.org/ind-wcc/wc1951-candplayoff.html) é separado.

`events.summarize` agrega os jogadores no conjunto da edição. A chave do pacote é insuficiente para a classificação de cada fase. Manter as 104 partidas, distinguir fase e local, recalcular classificação e tabela cruzada e verificar se outras edições têm o mesmo problema antes de republicar pacotes.

### D · Média · Amostra do resumo de análise

Em P1, abrir Resumo depois de 7/7. “ACPL 12.5 · 3 lances” nas pretas usa apenas 0 e 25 cp. O terceiro lance permitiu mate e tem perda em cp indefinida (`NULL`). Nas brancas, 31,7 usa 0, 39 e 56 cp em quatro lances avaliados. `review.metrics` e `summarize` excluem escores de mate do cálculo em cp, mas a interface reaproveita a cobertura geral. Exibir a amostra por métrica e a mudança para mate separadamente. Um erro que perde imediatamente não deve parecer irrelevante por causa da média.

### E · Média · Revisão e calendário em telas reais

- Em [1440 × 900](h0/04-critical.png), a primeira fileira fica abaixo do limite inicial da tela durante o enfileiramento. Em [390 × 844](h0/06-mobile.png), o tabuleiro começa a cerca de 563 px do topo e os controles de reprodução exigem rolagem. O [modo foco](h0/36-focus-mobile.png) já acomoda tabuleiro e controles. Reaproveitar essa composição. As capturas mostram momentos distintos da mesma partida.
- A árvore de acessibilidade identifica SAN e controles como “Próximo lance”. A linha da biblioteca expõe o botão “Sem análise” ou “Concluída” para abrir a revisão. Clicar no nome na célula não abriu a partida. Dar nome e destino claros ao acesso à partida. Não foi feita certificação com leitor de tela.
- Após a importação pública de J15, o seletor “Vincular torneio existente” [sai da tela](h0/28-cal-mobile.png). `document.documentElement.scrollWidth` mediu 1146 para 390 px e 2021 para 1440 px. `getBoundingClientRect().right` do único elemento de main fora da largura, um `select`, coincidiu com esses limites. Sem o evento longo a agenda ocupava 1440 em 1440 px.

### F · Média · Catálogo desconectado das estatísticas

P2 segue a Caro-Kann do Avanço. Sem as tags Opening e ECO, a lista mostra um traço, o painel informa ausência de dados e o explorador inicial não lista abertura registrada. `importer.store` usa metadados e `dashboard.py` agrupa por nome ou ECO. A navegação pelo catálogo conhece a linha. Distinguir classificação inferida, metadado de origem e caso desconhecido. Registrar a profundidade reconhecida e testar transposições. Trata-se de lacuna de cobertura, sem evidência de classificação incorreta quando os metadados estão presentes.

## Como reproduzir e interpretar a evidência

Linux, Python 3.13.5, FastAPI 0.165.0, python-chess com módulo chess 1.11.2, pypdf 7.2.0, Stockfish 17.1, Node 22.23.4, React 19.3.1, Vite 6.4.6, Playwright 1.65.2, Chromium 159.0.8154.6, pt-BR e America/Sao_Paulo. Dependências locais reutilizadas, lock do frontend idêntico. Em árvore limpa da referência, com os extras de teste e diagramas, Chromium e Stockfish disponíveis, configurar **antes** de subir a API. O início da aplicação pode executar limpeza de partidas diárias.

```bash
export CHESSBUILDER_DATA_DIR="$(mktemp -d)"
export CHESSBUILDER_AUTO_HISTORY=0 CHESSBUILDER_AUTO_SYNC=0
export CHESSBUILDER_STOCKFISH=/usr/games/stockfish
export PYTHONPATH="$PWD"
# Para J12 apontar CHESSBUILDER_SYZYGY_DIR para uma cópia local com KQvK.
# Para J09 preparar apenas a edição estudada.
python -c "from chessbuilder.db import migrate; migrate(); from chessbuilder.event_seed import install; install('Candidates1950')"
python -m uvicorn chessbuilder.main:app --host 127.0.0.1 --port 8000
```

Em outro terminal, `cd frontend && npm run dev`. Usar perfil de navegador novo. A execução H0 usou 18000 e 15173 com proxy equivalente em memória para não disputar portas com a suíte. Instalou a edição após P1. A ordem pode mudar IDs. Não executar `iniciar.sh` com os padrões pessoais para reproduzir a auditoria.

**P1.** Em Importar, informar Aluno e colar o PGN. Repetir. Para a falha sintética mudar White para Erro e começar por `1. e4 e4`. Conferir o resumo mesmo quando o HTTP é 200.

```pgn
[Event "H0"]
[Date "2026.12.01"]
[White "Teste"]
[Black "Aluno"]
[WhiteElo "1650"]
[BlackElo "1600"]
[TimeControl "600+5"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6?? 4. Qxf7# 1-0
```

**P2.** Manter os demais campos, trocar White para Rival, Date para 2026.12.02, Result para 0-1 e substituir o texto dos lances por `1. e4 c6 2. d4 d5 3. e5 Bf5 4. Nf3 e6 5. Be2 c5 6. Be3 cxd4 7. Nxd4 Ne7 8. O-O Nbc6 9. Bb5 a6 10. Bxc6+ Nxc6 11. Nxf5 exf5 12. Re1 Be7 0-1`. É uma derrota declarada das brancas em posição não terminal, usada para conferir a perspectiva.

**Oráculos de xadrez e persistência**

- Partidas → Sem análise → Analisar com Stockfish → Atualizar análise. Nesta execução, nível deep, 2 threads, hash 128 MB, MultiPV 2. Em Críticos selecionar 3...Nf6. O motor deu 3...g6 como principal e incluiu 3...Qe7. Depois de 3...Nf6, a dama captura em f7 com proteção do bispo de c4. O rei preto não pode capturá-la. Exigir o mate legal, sem congelar centipeões ou a ordem das variantes de outra execução.
- Táticas → Minhas partidas → Gerar e importar exercícios → Gerar das minhas partidas duas vezes → Iniciar sessão. Resolver conforme o lado, h5–f7 ou g7–g6. A primeira posição servida foi o mate das brancas, embora Aluno conduzisse as pretas. A segunda foi a prevenção do mate. Distinguir a perspectiva de treino da identidade do jogador.
- Livros → importar arquivo FEN com `r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4`. Abrir candidato, usar linha do livro `Qxf7#`, validar, aprovar, baixar FEN e PGN, treinar. O parser não registrou erros, a posição inicial coincidiu e `game.end().board().is_checkmate()` retornou verdadeiro. Reimportar o PGN em Livros preservou `h5f7`. Para PDF, uma página com a mesma FEN em texto digital.
- J12 começou em `7k/8/8/8/8/4K3/3Q4/8 w - - 0 1`, sem consulta remota. J15 usou o evento público [973585](https://s2.chess-results.com/tnr973585.aspx), abriu uma ficha e selecionou um participante apenas no banco descartável. Não houve inscrição externa. O ID FIDE de teste foi salvo sem consulta.
- Antes e depois de encerrar normalmente e reiniciar a API no mesmo diretório, os resultados das consultas abaixo coincidiram. Havia 104 históricas e 2 PGNs pessoais, job done com next_ply 8 e 7 avaliações, 2 tentativas pessoais e 1 de livro aprovadas, 1 de final ativa, 1 identidade, 1 repertório, 1 candidato de livro, 1 evento importado com seleção e 1 ficha, empate e a divergência de datas. O PDF, a reimportação, os testes de contas inválidas, repetição, bot e meta ocorreram depois desse corte.

```sql
PRAGMA integrity_check;
PRAGMA foreign_key_check;
SELECT source, count(*) FROM games GROUP BY source;
SELECT j.id, j.status, j.next_ply, count(a.ply) FROM jobs j
 LEFT JOIN move_analysis a ON a.job_id=j.id GROUP BY j.id;
SELECT t.source, a.status, count(*) FROM training_items t
 JOIN training_attempts a ON a.item_id=t.id GROUP BY t.source,a.status;
SELECT (SELECT count(*) FROM competitive_identity), (SELECT count(*) FROM repertoires),
 (SELECT count(*) FROM book_candidates), (SELECT count(*) FROM cr_players),
 (SELECT count(*) FROM cr_events WHERE selected IS NOT NULL);
SELECT t.end_date,c.end_date,r.result FROM tournaments t
 JOIN competitive_calendar c ON c.tournament_id=t.id
 JOIN tournament_rounds r ON r.tournament_id=t.id;
```

Os dois PRAGMAs retornaram `ok` e nenhuma violação, inclusive no fim do ensaio. Playwright registrou 50 capturas com texto do DOM e árvore de acessibilidade. As cinco imagens vinculadas foram inspecionadas visualmente e selecionadas para o repositório. No navegador exploratório, 288 respostas da API local, 286 HTTP 200 e duas 502 provocadas no caso A. Duas mensagens de erro no console correspondentes, zero eventos `pageerror` e `requestfailed`. O log da API registrou a SAN ilegal, sem traceback. As contagens incluem consultas periódicas. Não medem disponibilidade do serviço.

## Engenharia, versões e contexto

- A árvore inicial estava em `bb84f1d` com 35 entradas modificadas e 19 novas no status curto. A main local rastreada estava em `f66ce77` antes do fetch. A main remota incluiu os 108 pacotes de eventos em `510e063` e o treinador do PR #87 por `5660df3`. A reformulação de `bb84f1d` e alterações locais posteriores não integram a referência. Validar novamente os sintomas visuais ao integrar essa linha. Nada foi descartado.
- React/TypeScript via Vite → FastAPI local → SQLite em WAL. A inicialização inclui migrações, limpeza e trabalhadores de análise, livros, indexação, histórico e sincronização. Separar banco, arquivos auxiliares, navegador e diretórios de saída é indispensável para repetir a comparação.
- A [verificação combinada](../.github/workflows/ci.yml) usa Python 3.12 e Node 22. A execução remota consultada em `5660df3` teve sucesso. Os fluxos de produção dos pacotes e de metadados são separados. Entre os registros recentes houve falha de metadados de copas em `97c3e02`. Não atribuí a ela o erro de 1950.
- Na referência, `python -m pytest -q` deu 263 aprovados em 32,19 s com um aviso de depreciação. `python -m chessbuilder.tactical_benchmark` processou 12 casos sintéticos, sem fixtures inválidas. Em frontend, `npm test` deu 12 aprovados, `npm run build` passou e `npx playwright test --output="$(mktemp -d)"` deu 40 aprovados em 78,574 s de relógio da execução. Rodar a suíte com os servidores manuais de 8000/5173 parados e dados separados. Oito dos 17 arquivos de navegador contêm `page.route(`. A configuração compartilha um diretório temporário entre testes da execução. Os nove arquivos versionados de `frontend/test-results` geram ruído no Git. Não confundir simulações, capturas salvas e jornadas reais completas.
- Em **cópia isolada da árvore local**, 45 testes Python selecionados passaram e 2 foram pulados (guided, move_quality, weekly, coach_curriculum, endgame_move_feedback, book_batches). Em Playwright, 10 de 11 passaram (adaptive-search, historical-library, weekly, zz-coach-drills). Falhou `zz-coach-drills.pw.ts:15` e repetiu isolado com banco novo. Em 16/12, oito durações de 20 a 180 minutos não deram estratégia no dia zero. A API retornou estratégia em outros dias nas oito configurações. O planejador distribui blocos em quatro semanas. Fixar o calendário do ensaio e validar separadamente distribuição e acesso ao exercício. A falha ocorre antes da avaliação de precisão. Não demonstra regressão da main.
- GitHub retornou 42 issues abertas e nenhuma encerrada na busca de issues sem PRs. O PR #61 já foi integrado, superando a premissa temporal de #71. O #87 também foi integrado. Continuam faltando critérios verificados para fechar as issues. GitHub Projects bloqueado por ausência de `read:project`. Sem inferência sobre as colunas.

### Fontes de verdade e retrabalho

Não encontrei AGENTS.md ou SKILL.md próprios na referência. Usei a skill de QA abrangente do ambiente e as orientações Python e TypeScript. O README misturava integração com conclusão, ainda apresentava F30 em desenvolvimento e repetia o backlog. `architecture.md` descrevia módulos já ativos como futuros, `books.md` contradizia `diagrams.md` sobre OCR e `history-setup.md` não distinguia os pacotes locais. As correções documentais deste PR apontam às fontes existentes.

Há 25 arquivos em docs na referência. A fragmentação entre textos breves e a extensa tabela de roadmap exigem reconstruir o estado pelos PRs. O histórico contém cinco commits com o título iniciado por “Resolve regression edge cases” e cinco por “Fix offline event distribution”. Os primeiros têm cinco patch-ids distintos. São indícios de iteração, sem prova de cinco regressões. Não há par antes/depois controlado para atribuir uma regressão aos defeitos atuais.

Hierarquia proposta para a retomada, sem criar outro manual agora.

1. Regras transversais curtas em AGENTS.md quando consolidadas. Comandos verificáveis permanecem na CI e README.
2. README como entrada para o estado vigente, com commit, pendências e próxima ação. Este relatório é o registro de H0.
3. Issues como requisitos, com os IDs de jornada e resultados de aceitação. Evitar duplicar status no roadmap.
4. `docs/architecture.md` como mapa e documentos de domínio para decisões duradouras. Decisões específicas de implementação ficam no PR.
5. Testes, artefatos de execução e relatório por etapa como evidência. Guardar no Git somente exemplos curados e mínimos.

## Telemetria de referência

Corte histórico de 24 sessões locais iniciadas de 03 a 13/12/2026 UTC no diretório exato do projeto, incluindo 9 de subagentes. H0 é uma sessão separada de 16/12, **corte parcial às 22h56 UTC** após a navegação, antes do relatório, commit e PR. Não somar colunas nem comparar uma sessão com todo o histórico como se fossem a mesma carga.

| Medida | Histórico | H0 parcial |
|---|---:|---:|
| Entrada | 234.042.401 | 4.890.254 |
| Entrada em cache, já incluída | 229.597.312 | 4.786.316 |
| Entrada fora do cache, por diferença | 4.445.089 | 103.938 |
| Saída | 734.074 | 16.226 |
| Raciocínio, já incluído na saída | 208.553 | 755 |
| Total registrado | 234.776.475 | 4.906.480 |
| Eventos de compactação observados | 1 | 0 |
| Chamadas de ferramenta de nível superior | 1.832 | 76 |
| Leituras indicativas / repetidas na mesma sessão | 1.172 / 436 | 24 / 6 |

**Método.** Leitura local de `state_5.sqlite` em modo somente leitura, tabela threads, filtro por cwd e data UTC. Para cada caminho de sessão, usar só o último `token_count.info.total_token_usage`. Todos os totais históricos coincidiram com `tokens_used`. Contar registros `compacted` e itens de resposta `function_call`, `custom_tool_call` ou `web_search_call`. Contagens exatas dos registros disponíveis. Uma chamada exec pode agrupar muitas operações. Não há demonstração de completude do histórico após retenção ou retomadas. Os contadores não são uma fatura.

Os 68 eventos históricos task_complete com duração somam 27.466.169 ms, incluindo possíveis sobreposições. Houve 85 inícios e 15 abortos registrados. A janela de H0 até o corte foi de aproximadamente 676 s entre eventos. Os 120 itens históricos com papel user não identificam intervenções humanas. Não foi preciso solicitar decisão durante H0. Não havia série histórica confiável de jornadas, regressões ou correções por defeito. Em H0 houve uma repetição isolada da falha local e nenhuma tentativa de corrigir o produto.

**Estimativas.** Buscar no texto de exec o primeiro caminho após cat, head, tail ou sed -n, limitado a arquivos md, ts, tsx, py, json ou css existentes na árvore inicial. Contar ocorrências após a primeira por caminho e sessão. Pode incluir texto não executado e perder comandos compostos, aliases e ferramentas aninhadas. As 249 menções históricas a apply_patch também não equivalem a tentativas de correção. Cache alto e consultas repetidas sugerem oportunidades de reduzir recuperação de contexto. Não quantificam desperdício. Não houve acesso a painel de cobrança ou métricas oficiais adicionais de custo.

## Proposta H1–H7

| Etapa | Próxima entrega e critério de saída |
|---|---|
| H1 | Transformar A–D e o ciclo P1 em jornadas com dado inicial, ação, resultado, persistência e condição negativa. Fixar data, fuso, perspectiva, cobertura e identidade. Definir semântica do vínculo da agenda e aceitação com e sem motor. |
| H2 | Estender Playwright atual. Isolar dados por cenário ou grupo, controlar relógio, registrar console, HTTP, DOM e captura em falha. Separar dados simulados e motor real. Reproduzir A–D em teste antes das correções. Retirar resultados efêmeros do controle de versão em PR próprio. |
| H3 | PRs pequenos para conta inválida, precisão de datas, vínculo da agenda, fases históricas e amostras. Verificar antes/depois no mesmo cenário. Ensaiar migrações em cópias com reversão e preservar identidades e tentativas. |
| H4 | Tornar tabuleiro, SAN, controles e decisão de treino visíveis juntos. Testar teclado, nomes acessíveis, textos longos, localização e 390/1440 px. Verificar em especial E e F e comparar com o trabalho local antes de duplicar mudanças. |
| H5 | Revisão independente em árvore limpa. Repetir P1/P2, treino, exportação, alteração de torneio, repetição e recuperação de fila, com reinício normal e interrupção controlada. Exigir SQLite íntegro e nenhuma regressão crítica sem resolução. |
| H6 | Comparar o mesmo conjunto H1 em ambiente equivalente. Separar entrada com e sem cache, tempo de parede, duração agregada, chamadas, repetição, intervenção e defeitos reabertos por jornada verificada. Marcar ausências e variar uma condição por vez. |
| H7 | Demonstrar com dados sintéticos e acervo autorizado, roteiro curto de instalação e estudo, capturas aprovadas e limitações explícitas. Publicar só após revisão das licenças, privacidade, CI e aprovação de integração. |

Referências funcionais para os critérios de H1 e H4. A [revisão do Chess.com](https://support.chess.com/en/articles/10328363-how-do-i-use-game-review-on-the-app) orienta a passagem do erro à nova tentativa. As [funções do Lichess](https://lichess.org/features) orientam a continuidade entre tabuleiro, explorador pessoal e exercícios. A [pesquisa por posição do ChessBase](https://help.chessbase.com/CBase/18/Eng/searching_for_positions.htm) orienta a recuperação do acervo por critérios posicionais. Não foram copiados ativos nem fórmulas proprietárias.
