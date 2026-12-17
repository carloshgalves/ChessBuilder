# Operação do harness H2

[Resultados e limites](../h2.md) · [Matriz H1](../h1.md) · [Contrato de engenharia](../../.harness/README.md)

## Reprodução local

Usar uma árvore de trabalho limpa e descartável da revisão desejada. O Node e o Python devem estar no PATH. Usar o ambiente de CI, com Python 3.12, Node 22 e Stockfish instalado. A execução de referência local também funciona em Python 3.13. Na raiz, preparar uma vez.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test,diagrams]'
export CHESSBUILDER_STOCKFISH=/usr/games/stockfish
test -x "$CHESSBUILDER_STOCKFISH"
export CHESSBUILDER_AUTO_HISTORY=0 CHESSBUILDER_AUTO_SYNC=0
export CHESSBUILDER_DATA_DIR="$(mktemp -d)"
(cd frontend && npm ci && npx playwright install chromium && npm run build)
```

Se o lock da revisão não permitir npm ci, seguir o procedimento da CI com npm install na árvore descartável e conferir o diff do lock. A aplicação sob teste usa o build atual. Refazer o build após mudar a revisão. Não reutilizar dist de outra versão.

| Comando na raiz | Finalidade |
|---|---|
| `python -m pytest -q` | Regressão padrão, incluindo instrumentação |
| `node --test frontend/h2/lab.guard.mjs` | Limites de métodos, origem e rotas |
| `python -m pytest -q acceptance --tb=short` | E1–E7 específicos, um SQLite por teste |
| `node frontend/h2/journey.mjs` | Importação, motor, revisão, treino, reinício, queda e história no Chromium |

Executar as duas aceitações mesmo se a primeira falhar. Elas retornam erro diante de falhas conhecidas. O navegador retorna 2 em bloqueio instrumental. A CI mantém regressão separada e oferece a entrada manual **h2** em Verification para executar as duas aceitações e falhar se qualquer uma falhar. Sem xfail, retentativa automática de teste ou publicação de traces. Usar `-k` para repetir recortes do Pytest. Os testes legados continuam em tests e frontend/e2e.

O Pytest imprime um caminho h2-accept e o Node um h2-web. Guardar os dois diretórios privados. Cada execução usa caminhos novos. A revisão de referência é o HEAD. Verificar `git status --short` antes de atribuir um resultado ao commit. Exemplo de agregação com caminhos substituídos pelo operador.

```bash
umask 077
python .harness/evidence.py "$accept/results.jsonl" "$web/events.jsonl" > "$web/matrix.json"
(cd frontend && npx playwright show-trace "$web/trace-1.zip")
```

Cada linha de comparação se refere a uma variação. Usar task, journey, criterion, revision, step e epoch para ligar resultados, PNG, HTML, árvore acessível, rede e console. O relógio monotônico em ms mede tempo acumulado. Não somar os tempos dos passos. A saída agregada preserva repetições e rejeita revisões misturadas. Um erro anterior à comparação fica no relatório do executor. Conferir saída, quantidade e IDs esperados mesmo que todas as linhas disponíveis sejam positivas. A lista exercised indica recortes exercitados. A matriz humana aponta lacunas. Não publicar bancos, logs, sessões, headers, prompts ou traces.

## Fronteira de execução

Lab serve o build Vite e a API real na mesma origem efêmera, em loopback com chave por inicialização. O encerramento fecha contexto e trace, navegador e servidor. stop(true) força queda somente da API da própria fixture, em repouso. O próximo boot conserva o banco e recria navegador e servidor. A terceira época instala a cópia local de 1950 e adianta o relógio do módulo training em três dias para a repetição. O relógio de sistema fica intacto. Não extrapolar para queda durante escrita ou retenção humana.

A API nasce com HOME temporário, banco próprio e automações desligadas. O adaptador de teste devolve 404 em chamadas HTTPX de saída e recusa conexões Python externas. A bateria de transporte em Pytest usa MockTransport separado. A fronteira pressupõe checkout, dependências e executáveis locais confiáveis. Não é sandbox para código hostil. Chromium usa perfil limpo, sem downloads aceitos ou service workers. Só recursos estáticos e operações locais de estudo da lista de Lab são acessíveis pela página. A coordenação determinística pode preparar dados sintéticos por API fora dessa lista. O avaliador não recebe essa capacidade.

## Avaliação independente

Em Codex CLI 0.178.0 autenticado, gerar a prévia em cada papel. Revisar pacote, revisão, modelo, esforço e escopo. Usar o digest inspecionado apenas para o papel correspondente. Não passar o plano de provas, o diff, as conclusões anteriores ou as soluções aos avaliadores.

```bash
python .harness/interactive.py user
python .harness/interactive.py user --run "$digest_user"
python .harness/interactive.py qa
python .harness/interactive.py qa --run "$digest_qa"
```

O adaptador de despacho usa flow.route, pacote cego e impressão digital dos instrumentos, da fonte de P1 e do build. Preserva o dispatcher textual existente. Cada execução abre um codex exec em diretório vazio com config de usuário ignorada, sem shell, execução unificada, plugins, apps, web ou subagentes. O MCP stdio h2 expõe apenas board, até 24 ações em 420 segundos. O exec interno da CLI orquestra chamadas MCP. O avaliador pode ler a tela, clicar por nome, preencher, colar P1, abrir seções, selecionar, marcar, usar setas, jogar por casas, rolar, atualizar e reiniciar. Nenhum argumento de arquivo, script, seletor ou URL. A resposta combina imagem e até 6 mil caracteres da árvore. O registro integral fica local. Uma rota recusada, ausência de interação ou resposta inválida exige investigação do instrumento. Conferir mudanças renderizadas e SQL antes de classificar um relato.

Para nova missão editar GOALS e os critérios no adaptador, revisar a neutralidade e gerar nova prévia. As duas missões padrão usam perfil intermediário e objetivos diferentes de treino e recuperação. Um avaliador novo que viu um defeito descrito só pode reproduzi-lo. Não somar sua descoberta à de uma exploração cega.

O diretório h2-blind contém lab (referência à execução), session, stderr e, quando a validação termina, summary.json. Para conciliar consumo, informar opcionalmente a evidence.py `--main ARQUIVO` e um `--delegated ARQUIVO` por consulta. Fornecer cada sessão local completa até o corte uma única vez, nunca a sessão e sua cópia CLI. measure.py confere somas e estima repetições de menções de leitura. Conferir modelo e esforço efetivos, distinguir entrada em cache e sem cache, raciocínio já contido na saída e duração de parede. Registrar à parte no livro privado os handoffs, intervenções, correções e achados conforme o contrato de engenharia. Não atribuir consumo proporcional a cada clique.
