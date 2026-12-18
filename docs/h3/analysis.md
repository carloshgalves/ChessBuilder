# H3.3 · Estudo por fase e amostras do relatório

Base 50420ad, implementação aa7ec0a. [F1–F3](../h1/dados.md) e [M3](../h1/estudo.md). Evidência do desenvolvedor, pendente de avaliação independente. Retenção e transferência exigiriam acompanhamento de treino e ficam fora desta verificação de exatidão.

## Reprodução e decisão

Na base, `python -m pytest -q acceptance -k 'phases or sample or package_again or unknown_result'` deu 3 falhas e 2 êxitos. A edição inteira alimentava uma só soma de pontos e a publicação validava apenas a contagem. Em 1950 os dois primeiros somavam 19,5 e 18,5 em 32 jogos. As médias de perda em cp estavam certas, mas descartavam a contagem das contribuições ao expor o resultado. A interface usava todos os lances analisados.

O corpus é identificado por edição e proveniência. Os valores exatos de Event guardados em historical_entries distinguem Candidats Tournament e Candidats Playoff 1pl no pacote de 1950. O vínculo da partida com o corpus é importante porque um mesmo jogo pode ter cabeçalhos diferentes em outra edição. Não inferimos a fase por local, ano, data, rodada ou jogadores. Novos rótulos nessa edição ficam pendentes. Outras edições continuam no fluxo existente e precisam de fonte própria antes de adotar a divisão.

Em `GET /api/events/Candidates1950`, phase seleciona main por padrão, playoff, inventory ou pending quando houver pendências. Cada item de phases fornece games e game_ids da fase. A publicação informa o inventário. Inventário e pendências não geram placar. O seletor, a tabela cruzada e o retorno da revisão mantêm o recorte. Jogos com resultado * ficam disponíveis sem pontos nessa edição. A classificação oficial continua separada do cálculo local.

Em `GET /api/games/{id}?job_id=…`, total conta os lances por cor a partir da posição inicial. Cada média traz a própria contagem em accuracy_n, acpl_n e expected_score_loss_n. Mantivemos win-loss-mean-v2. Mates entram na precisão quando há avaliação, ficam fora do ACPL e podem ser inspecionados por lance. A expectativa exige ambas as distribuições WDL válidas. Cobertura de armazenamento e cobertura das métricas são medidas distintas. Nenhum cálculo adicional do motor é necessário.

## Persistência e reversão

Sem DDL ou alteração de PGN. O detalhe de 1950 reconta a fase na transação de leitura, inclusive com cache antigo de mesma cardinalidade. Publicação e reinstalação atualizam o resumo derivado. Na reinstalação a publicação é reconferida sob BEGIN IMMEDIATE. O custo da recontagem cresce com o tamanho da edição e só foi ensaiado neste pacote pequeno.

O teste test_warm_legacy_publication_and_rollback em cópia temporária introduz o cache conjunto antigo, faz backup SQLite, verifica leitura, segunda instalação, reabertura, REINDEX e republicação. Compara integralmente registros de jogos, lances, vínculos, corpora, jobs e análises. Restaura o backup na cópia, verifica o cache anterior, integrity_check e foreign_key_check. Para voltar à versão anterior é preciso restaurar também o cache anterior junto da versão correspondente, pois o leitor antigo presume um único placar. Não restaurar um backup sobre dados pessoais modificados. Não houve ensaio em banco pessoal nem teste de interrupção durante uma escrita.

## Verificação local

- Mesmo recorte de acceptance passou 5/5. O pacote real deu 90 jogos e 12/18 para ambos no principal, 14 jogos e 7,5/14 e 6,5/14 no desempate. IDs disjuntos, união de 104. Testes sintéticos cobrem sede e rodadas iguais, edição paralela, duplicata, fase pendente, resultado indeterminado e ordenação 2 antes de 10.
- `python -m pytest -q tests/test_analysis_samples.py tests/test_review.py tests/test_event_seed.py tests/test_historical_events.py` passou 24/24, com aviso de depreciação do TestClient. As avaliações controladas verificam 12,50 em 2/3 e 31,67 em 3/4, precisão 100%, WDL 0,30, mate isolado, retirada de avaliação e reabertura do job.
- Em frontend, `npm test` passou 12/12 e `npm run build` passou com aviso de tamanho de bundle. Na raiz, `node frontend/h3/analysis.mjs` usa o laboratório H2 isolado após o build. Chromium e Stockfish reais, reinício da API e navegador, resumo, salto para mate, confronto e rodada 1 nas duas fases com ida e volta. A primeira inspeção visual mostrou 30,3 em 3/4 e 15,0 em 2/3 e os lances 4. Qxf7# e 3… Nf6. Valores de motor podem variar. O teste exige as amostras e a persistência, sem fixar a avaliação.
- A primeira execução do roteiro parou no seletor de rodada. A captura revelou a caixa de seleção acessível e o roteiro passou a consultá-la por papel. Pendência e edição paralela foram verificadas na API. A inspeção visual própria cobriu desktop em 1440 × 900.

QA encontrou ainda uma partida manual sem fase comprovada que elevou o inventário a 105 e causou HTTP 409. Em 4b046e4 o vínculo com o acervo publicado passa a separar os jogos comprovados dos acréscimos manuais. O Chromium mostrou o inventário de 105 e a partida extra em Fase pendente sem placar. As 104 do pacote continuam divididas em 90 e 14. A falta de um vínculo obrigatório do pacote ainda impede sua validação. A regressão inclui rótulo de evento copiado, importação anterior à instalação, reabertura e republicação.
