# H3.1 · Identidade de conta e competição

Recorte [A1, A2 e C3](../h1/dados.md). Comparação local de 50420ad com 1500f6d em bases sintéticas. Evidência da implementação, sujeita a QA independente.

## Decisões e evidência

- **A1** · Duas falhas de descoberta e seis controles de espera na base H2. A gravação ocorria antes de consultar a fonte. Agora a lista de arquivos válida ou o sucesso HTTP do fluxo confirma a conta. O 404 de descoberta identifica fonte, usuário e correção. Falhas mensais e de rating têm tratamento distinto. Há quatro tentativas no máximo. Esperas acima de 60 s devolvem 503 com Retry-After e adiam a próxima consulta automática quando detectadas por ela. Nenhuma remoção de contas legadas. A suíte cobre conta vazia, falha de rating, cursor preexistente, transientes e retomada.
- **A2** · Nas duas fontes, a ordem de importação de X trocava duas vitórias por uma vitória e uma derrota. O painel separa X com subtotais por conta e inclui a vitória em Y. O inventário conserva duas partidas, três vínculos e dois jobs na fila inicial. Conta e cor restringem o mesmo vínculo na biblioteca, no painel, na gestão do tempo, na prévia e na fila. A suíte varia ordem e caixa, repete o identificador em outra plataforma e sobrepõe importação manual à automática. Os PGNs e a coluna original de cor permanecem intactos.
- **C3** · O número inicial reutilizado selecionava 654321 no lugar de 123456. A atualização usa o ID FIDE único nas duas listas para remapear seleção, fichas e adversários na mesma transação. Uma ficha preservada indica a data do cache. Sem correspondência inequívoca, o resultado aguarda nova confirmação e a versão anterior da ficha fica arquivada. A tela envia a versão da lista ao confirmar. A rodada local e a ficha publicada mantêm origens independentes. A suíte confere empate local de 0,5, IDs FIDE e CBX distintos, renumeração e ID duplicado ou ausente.
- **Partida em curso** · A pessoa declara início em Torneios e término pela faixa de bloqueio. O estado fica no SQLite. A interface suspende estudo e recomendações e a API rejeita novos pedidos de assistência com 423. Perfil, importação e operações administrativas de calendário continuam disponíveis. A data do torneio não ativa o bloqueio. A suíte exercita dois ciclos no mesmo dia, inclusive consulta após reabertura.

## Repetição e limites

Usar diretório temporário novo, CHESSBUILDER_AUTO_HISTORY=0 e CHESSBUILDER_AUTO_SYNC=0. Na raiz, executar o comando abaixo. No recorte da H2 isolado, usar apenas o arquivo de jornadas com o mesmo filtro. A base registrou 7 falhas e 6 controles verdes.

```sh
python -m pytest -q tests/test_{identity,foundation,chess_results,my_profile,dashboard,time_management,engine,review,auto_sync,importer,training_goals,tournaments}.py acceptance/test_journeys.py -k 'not test_journeys or missing_account or backoff or homonyms or perspective' --tb=short
export PYTHONPATH=$PWD
(cd frontend && npm test && npm run build)
node frontend/h3/identity.mjs
(cd frontend && ./node_modules/.bin/playwright test e2e/analysis.pw.ts e2e/dashboard-refresh.pw.ts --output="$(mktemp -d)")
```

Em 1500f6d passaram 75 testes de backend no recorte, 12 testes do frontend, a compilação, a jornada de identidade e três regressões Playwright. Python 3.13 e Node 22 locais. O TestClient exigiu execução fora do sandbox de rede. Houve aviso de depreciação do cliente HTTP e de tamanho de pacote do Vite.

A jornada usa o servidor H2 isolado, três inicializações e três navegadores limpos sobre a mesma base. Verifica rejeição de conta, SQLite, subtotais, filtros de conta e cor e retomada após reinício durante o bloqueio. As fontes externas são sintéticas. Sem validação de provedor ao vivo, homologação federativa ou medição em grande volume. A restrição depende da declaração local. Processamento já iniciado em segundo plano pode terminar. Outras abas consultam o estado no foco e a cada cinco segundos, além de receber o aviso de armazenamento local. A política não controla ferramentas externas ou acesso direto ao arquivo.

Ensaio em cópias descartáveis por SQLite backup. Criar base usando o código de 50420ad, duplicar, executar duas migrações, abrir o evento, entrar e sair do modo competitivo, duplicar novamente e abrir a última cópia com o código anterior. Foram comparadas linhas completas de duas contas, uma partida, dois movimentos, dois vínculos, um evento e uma ficha. Mesmas linhas, integridade ok e nenhuma violação de chave estrangeira nas três bases. Este lote acrescenta tabelas sob demanda e mantém user_version. Para reversão, interromper os escritores, guardar a base atual e validar uma cópia anterior antes de restaurar. A versão anterior desconhece o bloqueio e pode trocar homônimos em nova atualização. Repetir a validação sobre o esquema integrado antes de qualquer uso em dados pessoais.

### Contraprova de QA

Em 389c0c1, com lista local antiga e dois homônimos já renumerados na fonte, uma ficha sem ID substituiu a anterior sob o ID errado. O novo teste reproduziu HTTP 200. A atualização agora exige ID FIDE único na lista e coincidente na ficha de homônimo. ID ausente ou divergente devolve 409 antes da escrita. Na repetição do roteiro de QA o adversário original permaneceu associado ao mesmo ID ao passar de número 7 a 8. Passaram 17 testes de identidade e Chess-Results. A regra é conservadora quando a fonte não publica o identificador.
