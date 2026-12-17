# Comparações de H2 em 950e808

[Interpretação e lacunas](../h2.md) · [Execução](operacao.md)

Primeira execução consolidada em dados sintéticos. A1 usa nomes fictícios e A3 simula endereços sem acesso externo. B1 testa o dia separadamente da presença de hora. M3 verifica o denominador explícito. Os códigos e a ordem dos campos seguem [Pytest](../../acceptance/test_journeys.py) e [Playwright](../../frontend/h2/journey.mjs). O número entre parênteses é a última captura anterior à comparação no navegador.

| Lote | Critério | Teste ou passo | Esperado | Observado | Resultado |
|---|---|---|---|---|---|
| E1 | A1 | test_missing_account[lichess] | `[]` | `[["lichess","h2missing",null]]` | falhou |
| E1 | A1 | test_missing_account[chess.com] | `[]` | `[["chess.com","h2missing",null]]` | falhou |
| E1 | A1 | test_backoff[429-chess.com] | `[4,[3,3,3]]` | `[4,[3,3,3]]` | passou |
| E1 | A1 | test_backoff[429-lichess] | `[4,[3,3,3]]` | `[4,[3,3,3]]` | passou |
| E1 | A1 | test_backoff[503-chess.com] | `[4,[3,3,3]]` | `[4,[3,3,3]]` | passou |
| E1 | A1 | test_backoff[503-lichess] | `[4,[3,3,3]]` | `[4,[3,3,3]]` | passou |
| E1 | A1 | test_backoff[timeout-chess.com] | `[4,[1,2,4]]` | `[4,[1,2,4]]` | passou |
| E1 | A1 | test_backoff[timeout-lichess] | `[4,[1,2,4]]` | `[4,[1,2,4]]` | passou |
| E1 | A1 | após 404 e reinício (8) | `[]` | `[{"id":2,"source":"chess.com","username":"h2missing"},{"id":1,"source":"lichess","username":"h2missing"}]` | falhou |
| E1 | A1 | cadastro na tela (9) | `false` | `true` | falhou |
| E1 | A2 | test_perspective[order0-chess.com] | `[1,1,0]` | `[2,2,0]` | falhou |
| E1 | A2 | test_perspective[order0-lichess] | `[1,1,0]` | `[2,2,0]` | falhou |
| E1 | A2 | test_perspective[order1-chess.com] | `[1,1,0]` | `[2,1,1]` | falhou |
| E1 | A2 | test_perspective[order1-lichess] | `[1,1,0]` | `[2,1,1]` | falhou |
| E1 | A3 | test_stream_restart | `[[[1,"X"]],[[null]],[1,0],[[1,"X"],[2,"Y"]]]` | `[[[1,"X"]],[[null]],[1,0],[[1,"X"],[2,"Y"]]]` | passou |
| E1 | A3 | test_month_overlap | `[["2024/01","2024/03"],[1,0],true,4]` | `[["2024/01","2024/03"],[1,0],true,4]` | passou |
| E1 | A4 | test_pgn | `[2,1,true,[[7],[24]]]` | `[2,1,true,[[7],[24]]]` | passou |
| E1 | A4 | importar (0) | `1` | `1` | passou |
| E2 | B1 | test_civil_precision | `"2026-12-01"` | `"2026-12-01T00:00:00+00:00"` | falhou |
| E2 | B1 | America/Sao_Paulo (2) | `"01/12/2026"` | `"30/11/2026"` | falhou |
| E2 | B1 | UTC (10) | `"01/12/2026"` | `"01/12/2026"` | passou |
| E2 | B2 | test_utc | `["11-30 21:00","12-01 00:00"]` | `["11-30 21:00","12-01 00:00"]` | passou |
| E2 | C1 | test_calendar[04] | `["2027-02-04",1,"levar relógio","2027-02-03"]` | `["2027-02-03",1,"levar relógio","2027-02-03"]` | falhou |
| E2 | C1 | agenda após reinício (8) | `["2027-02-04","levar relógio"]` | `["2027-02-03","levar relógio"]` | falhou |
| E2 | C2 | test_calendar[05] | `["2027-02-05",1,"levar relógio","2027-02-03"]` | `["2027-02-03",1,"levar relógio","2027-02-03"]` | falhou |
| E2 | C3 | test_homonyms | `["123456"]` | `["654321"]` | falhou |
| E2 | C4 | test_offline_rating | `{"period":"2026-Nov","standard":1700,"rapid":1750,"blitz":null}` | `{"period":"2026-Nov","standard":1700,"rapid":1750,"blitz":null}` | passou |
| E3 | F1 | test_phases | `[12,12]` | `[19.5,18.5]` | falhou |
| E3 | F1 | Bronstein principal (16) | `true` | `false` | falhou |
| E3 | F2 | test_package_again | `[105,true,1]` | `[105,true,1]` | passou |
| E3 | F2 | volta à edição (16) | `true` | `true` | passou |
| E3 | F3 | test_unknown_result_and_order | `[[],["2","10"]]` | `[[],["2","10"]]` | passou |
| E4 | M1 | test_interrupted_job_with_gap | `[3,[2,5,6,7],7,true]` | `[3,[2,5,6,7],7,true]` | passou |
| E4 | M1 | prévia (1) | `null` | `null` | passou |
| E4 | M1 | cobertura e unicidade (1) | `[1,7,7]` | `[1,7,7]` | passou |
| E4 | M1 | reinício (9) | `[1,7]` | `[1,7]` | passou |
| E4 | M1 | queda em repouso (14) | `7` | `7` | passou |
| E4 | M1 | SQLite (14) | `[[["ok"]],[],[[1,1],[1,2],[1,3],[1,4],[1,5],[1,6],[1,7]]]` | `[[["ok"]],[],[[1,1],[1,2],[1,3],[1,4],[1,5],[1,6],[1,7]]]` | passou |
| E4 | M2 | test_no_engine | `[null,0,null,"Qxf7#",true]` | `[null,0,null,"Qxf7#",true]` | passou |
| E4 | M2 | mate (1) | `[-1,"h5f7"]` | `[-1,"h5f7"]` | passou |
| E4 | M3 | test_sample[black-losses0-12.5] | `[12.5,3,2]` | `[12.5,3,null]` | falhou |
| E4 | M3 | test_sample[white-losses1-31.67] | `[31.67,4,3]` | `[31.67,4,null]` | falhou |
| E4 | M3 | denominadores no resumo (5) | `[true,true]` | `[false,false]` | falhou |
| E4 | M3 | denominadores no resumo (13) | `[true,true]` | `[false,false]` | falhou |
| E4 | M4 | test_history | `[2,1,1,1600]` | `[2,1,1,1600]` | passou |
| E4 | M4 | test_cutoff[10] | `0` | `0` | passou |
| E4 | M4 | test_cutoff[11] | `1` | `1` | passou |
| E5 | R1 | casas e comandos visíveis America/Sao_Paulo (2) | `66` | `66` | passou |
| E5 | R1 | perspectiva (3) | `["r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3","h8",true]` | `["r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3","h8",true]` | passou |
| E5 | R1 | foco mantém posição (6) | `"r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4"` | `"r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4"` | passou |
| E5 | R1 | retorno do foco (6) | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",true]` | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",false]` | falhou |
| E5 | R1 | casas e comandos visíveis UTC (10) | `66` | `64` | falhou |
| E5 | R1 | perspectiva (11) | `["r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3","h8",true]` | `["r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3","h8",true]` | passou |
| E5 | R1 | foco mantém posição (14) | `"r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4"` | `"r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4"` | passou |
| E5 | R1 | retorno do foco (14) | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",true]` | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",false]` | falhou |
| E5 | R1 | relógios (14) | `[["black","Aluno (1600)","9:52"],["white","Teste (1650)","9:59"]]` | `[["black","Aluno (1600)","9:52"],["white","Teste (1650)","9:59"]]` | passou |
| E5 | R1 | relógios invertidos (14) | `[["white","Teste (1650)","9:59"],["black","Aluno (1600)","9:52"]]` | `[["white","Teste (1650)","9:59"],["black","Aluno (1600)","9:52"]]` | passou |
| E5 | R1 | abertura e ECO (15) | `[true,true]` | `[true,true]` | passou |
| E5 | R2 | Qh5 (2) | `"r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"` | `"r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"` | passou |
| E5 | R2 | Nf6 (3) | `"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"` | `"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"` | passou |
| E5 | R2 | mate (3) | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",true]` | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",true]` | passou |
| E5 | R2 | prévia sem solução (6) | `["r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3",false]` | `["r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3",false]` | passou |
| E5 | R2 | resposta oculta (7) | `false` | `false` | passou |
| E5 | R2 | Qh5 (10) | `"r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"` | `"r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"` | passou |
| E5 | R2 | Nf6 (11) | `"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"` | `"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"` | passou |
| E5 | R2 | mate (11) | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",true]` | `["r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4",true]` | passou |
| E5 | R3 | test_explorer | `[2,{"e2e4":2}]` | `[2,{"e2e4":2}]` | passou |
| E6 | T1 | test_opportunities | `[8,2,0.25,[0.0715,0.5907],"limited"]` | `[8,2,0.25,[0.0715,0.5907],"limited"]` | passou |
| E6 | T2 | test_preview_empty | `[[[],[]],[]]` | `[[[],[]],[]]` | passou |
| E6 | T3 | repetição e posições (6) | `[0,true,true]` | `[0,true,true]` | passou |
| E6 | T3 | defesa pela interface (7) | `1` | `1` | passou |
| E6 | T3 | defesa reaberta (9) | `[1,1]` | `[1,1]` | passou |
| E6 | T3 | erro e ajuda (14) | `[0,true]` | `[0,true]` | passou |
| E6 | T4 | test_due | `[[[],[1],[1]],[[1]]]` | `[[[],[1],[1]],[[1]]]` | passou |
| E6 | T4 | repetição após três dias simulados (14) | `[true,1,0]` | `[true,1,0]` | passou |
| E6 | T5 | test_cohort[1-100-insufficient] | `[1,1,"insufficient",0.921]` | `[1,1,"insufficient",0.921]` | passou |
| E6 | T5 | test_cohort[8-1-improving] | `[8,8,"improving",-0.321]` | `[8,8,"improving",-0.321]` | passou |
| E6 | T5 | test_cohort[40-1-improving] | `[40,40,"improving",-0.696]` | `[40,40,"improving",-0.696]` | passou |
| E7 | J10 | test_book_roundtrip | `["r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4","h5f7",true,"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"]` | `["r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4","h5f7",true,"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"]` | passou |
| E7 | J12 | test_queen_simulated | `["win","win"]` | `["win","win"]` | passou |
| E7 | J20 | test_bot | `[2,true,605,false,"rnbqkbnr/pppp1ppp/4p3/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"]` | `[2,true,605,false,"rnbqkbnr/pppp1ppp/4p3/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"]` | passou |
