# Datas e calendário · H3.2 D4

[B1, B2, C1 e C2](../h1/dados.md) sobre 50420ad. Antes da mudança, o recorte de H2 retornou três falhas e um acerto. A importação acrescentava meia-noite e a edição do torneio mantinha 03/02 na agenda. A conversão isolada de um instante explícito já passava.

## Contrato

Uma data PGN completa sem hora segura é um dia ISO. Apenas o par válido UTCDate e UTCTime define um instante PGN. Metadados temporais explícitos do provedor continuam prioritários. Dias incompletos ficam sem valor normalizado e o PGN preserva as tags. A biblioteca e a revisão mostram a mesma data. A biblioteca, o painel e o relatório de tempo usam o fuso IANA do navegador, parâmetro opcional `tz` com padrão UTC na API. Cada limite local é convertido separadamente. O limite superior é o início do dia seguinte, exclusivo. O cache do painel separa fusos. A distribuição de horas UTC só inclui instantes.

Uma edição local atualiza as duas datas da agenda por tournament_id na transação do torneio. A agenda lê datas da origem local sob bloqueio de escrita, inclusive ao receber um formulário antigo. Nome, notas e situação continuam locais. Datas de evento público continuam manuais. Divergência prévia interrompe a edição com 409 até a confirmação na agenda de alinhar ou desvincular. A resolução explícita usa resolve_dates igual a align ou unlink no PUT.

## Cópias e reversão

Na versão 16, a coluna games.date_uncertain identifica a meia-noite legada de partida pessoal sem comprovação equivalente no PGN. Não há regravação de played_at nem do PGN. A incerteza aparece na biblioteca e na revisão e exclui a partida de recortes diários. Pode abranger uma meia-noite real de provedor sem tags equivalentes. A migração percorre jogos existentes e lê cabeçalhos candidatos. O custo em base grande ainda não foi medido.

Ensaio sintético em test_legacy_copy_and_rollback com SQLite backup, esquema 15 reconstruído, duas migrações e reversão em segunda cópia. Com processos parados, conservar a cópia original e a versão 16 intactas. Na cópia descartável exclusiva deste lote com SQLite 3.35 ou posterior, iniciar BEGIN IMMEDIATE, executar ALTER TABLE games DROP COLUMN date_uncertain e PRAGMA user_version=15, conferir integrity_check, foreign_key_check e valores anteriores antes do COMMIT. Não rebaixar um esquema com outras migrações por esse procedimento. A versão antiga não entende a incerteza nem a nova semântica de dias. Reverter código não desfaz edições posteriores.

## Verificação

Em ambiente isolado com automações desligadas e diretório de dados temporário, executar da raiz.

```sh
python -m pytest -q acceptance/test_journeys.py tests/test_{dates_calendar,dashboard,time_management,review,importer,tournaments,my_profile}.py -k 'not test_journeys or civil_precision or test_calendar or test_utc'
(cd frontend && npm test && npm run build)
node frontend/h3/dates.mjs
```

O navegador abre três vezes sobre a mesma base com nova API e Chromium, primeiro em São Paulo, depois UTC e São Paulo. Compara API, SQLite e DOM e grava imagens privadas em diretório temporário. A interrupção durante a gravação é simulada por RAISE(ABORT) entre os dois UPDATEs. Não foi ensaiada queda de energia. As rotas externas e um calendário público real ficam fora do ensaio. A validação independente e a regressão após integração continuam com QA.

Resultado no clone isolado antes da integração em 17/12/2026. Passaram os 32 testes Python selecionados, incluindo quatro de H2, os 12 testes Vitest e as três aberturas no navegador em 390 e 1440 px. Build concluído com aviso de tamanho de pacote. O TestClient emitiu aviso de depreciação do httpx. A imagem de 390 px mostra quebra do título de 200 caracteres e controles visíveis.

Na integração, a prévia da fila divergiu da biblioteca nas bordas locais do dia. O teste de paridade falhou com dois jogos excedentes e um ausente. O filtro compartilhado agora alcança prévia, enfileiramento e operações em lote. Os 16 testes de calendário e motor passaram. Na cópia da jornada H2 com 106 partidas, 19 avaliações, 7 meios-lances analisados e três tentativas, a migração dupla e a reversão em outra cópia preservaram contagens e valores das 64 tabelas comparadas. O contador de invalidação do painel ficou fora da comparação.
