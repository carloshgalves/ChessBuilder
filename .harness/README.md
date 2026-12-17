# Operação de engenharia do ChessBuilder

Entrada pelo [estado vigente](state.md). Para uma correção comum, consulte só o papel responsável, o requisito versionado e o domínio no [índice](index.json). Use o roteador para decidir ou delegar quando útil. Nenhum serviço, banco, instalação de framework ou mecanismo de aprovação adicional é necessário.

## Três camadas

1. **Compartilhada.** [AGENTS.md](../AGENTS.md) concentra regras de trabalho. [Estado](state.md) aponta para a intenção, autoridade, decisão vigente e próxima ação. Cada história tem uma referência canônica e versão. Ler a issue, especificação ou pedido pertinente antes de preparar o recorte. Resolver divergência com o proprietário, sem deduzir aceite do status Git.
2. **Especializada.** [Orquestrador](roles/orchestrator.md), [analista](roles/analyst.md), [UX](roles/ux.md), [arquiteto](roles/architect.md) e [desenvolvedor](roles/developer.md). [QA](roles/qa.md) e [usuário](roles/user.md) são temporários. O pacote seleciona as chaves do papel e domínio. Para aprofundar, use --topic em flow.py. Recortes #Lx-Ly usam linhas inclusivas. Confira o conteúdo ao mudar arquivos, pois linhas válidas podem ter mudado de sentido. O índice aponta para documentos existentes. [Pedagogia](pedagogy.md) separa evidência de hipóteses.
3. **Temporária.** Manter tarefa, passagem, resultados, falhas descartadas e eventos em diretório privado fora do Git. Na retomada, passar a última decisão aplicável, pendências, critério e prova mínima. Promover decisões duradouras ao documento ou issue pertinente. Manter medições históricas fora da abertura. Consultar [H0.1](../docs/h0-1.md) e [H0](../docs/auditoria-h0.md) apenas por necessidade.

## Uso local

Na raiz, Python 3.11+ e biblioteca padrão. Os exemplos são simulações de processo. O catálogo pode conter instruções do provedor. Não o versionar.

```bash
work=$(mktemp -d)
codex debug models > "$work/models.json"
python3 .harness/flow.py @training --models "$work/models.json"
python3 .harness/flow.py @training --models "$work/models.json" --pack > "$work/packet.json"
python3 .harness/flow.py @storage --models "$work/models.json" --topic identity --pack > "$work/storage.json"
python3 .harness/flow.py @git
python3 -m pytest -q tests/test_harness_flow.py tests/test_harness_metrics.py
```

Use arquivo JSON ou `-` para stdin no lugar de `@training`. [Exemplos](examples.json) cobrem D0–D5. O plano de flow.py **não executa comandos**, não inicia agentes, não altera Git e não aceita decisões de autorização da tarefa. `planned` indica recomendação. `classify` pede apenas desambiguação. `blocked` exige ler blockers, mesmo com exit 0 de planejamento. Entrada inválida ou pedido de pacote bloqueado retorna 2. Se o catálogo da CLI não corresponder ao executor, consultar a lista nativa dele. Não assumir equivalência nem substituir modelo em silêncio.

### Despacho opcional

Para avaliação interativa em aplicação isolada, consultar [H2](../docs/h2/operacao.md). As restrições a imagens estáticas abaixo se aplicam ao dispatcher textual.

[dispatch.py](dispatch.py) usa o plano de flow.py. Sem `--run`, mostra o digest do lote, os papéis, gates, modelos, esforços, pacotes e número máximo de sessões. O operador confere o escopo autorizado, os arquivos, o catálogo e até a rota de correção antes de fornecer o valor de `approval` fora do JSON. Ele substitui a conferência etapa a etapa só nesse lote. Não há autenticação pelo hash. Nunca encadear automaticamente a prévia com a liberação. Alterar o rascunho, o pacote, o instrumento ou a rota exige nova conferência.

Para reproduzir o ensaio com o catálogo e diretório temporário acima, prepare o caso sintético abaixo. Use apenas dados autorizados para envio ao modelo.

```bash
python3 - "$work/task.json" <<'PY'
import json, sys
t = json.load(open(".harness/examples.json"))["copy"]
t.update(independent=True,
         goal="Revisar rótulo português. A versão correta é “Abrir análise”. Autor deve devolver só o texto corrigido.",
         criteria=["AC1 rótulo idêntico a Abrir análise, incluindo acentuação, sem aspas"])
with open(sys.argv[1], "w") as f:
    json.dump(t, f)
PY
printf %s 'Abrir analise' > "$work/draft"
python3 .harness/dispatch.py "$work/task.json" --models "$work/models.json" --review --draft "$work/draft"
# Somente após conferir o lote, definir approval com o valor inspecionado.
python3 .harness/dispatch.py "$work/task.json" --models "$work/models.json" --review --draft "$work/draft" \
  --run "${approval:?lote ainda sem liberação}" > "$work/results.jsonl"
```

- Para uma consulta, omitir `--review --draft ARQUIVO`. Usar `--role user` ou `--role qa` para avaliação avulsa quando prevista. A única operação D0 executável aqui é `@git` com `git status --short`. Saída local inclui nomes de arquivos. Testes e métricas continuam nos scripts próprios.
- Com `--review`, a sequência precisa começar com responsável único e QA. Sem rascunho, gerar artefato primeiro. Com rascunho de até 2.000 caracteres, começar pelo QA. Em ambos os casos, o QA transcreve o original e informa veredito e evidência. O programa exige correspondência literal. Um finding volta diretamente ao responsável com o artefato e a observação. Recalcular nível com uma falha e reavaliar a correção em sessão nova. Máximo de quatro consultas, ou três com rascunho. Nenhuma sessão supervisora.
- Cada consulta usa `codex exec --json --output-schema` em pasta temporária nova, leitura apenas, sem histórico herdado. Desliga apps, plugins, shell, execução unificada, busca web e subagentes. Aceita texto e imagens PNG de docs/h0. Recusa outras ferramentas e bloqueia visual sem imagem. Limites por chamada de 36.000 bytes de texto e 120 s. A imagem, o ambiente e a geração ficam fora da estimativa. Execução local pressupõe código confiável, cliente compatível e árvore estável durante o lote.
- Cada linha privada guarda papel, nível, modelo e esforço **pedidos**, ID, uso, duração e resultado. Para conciliar, comparar localmente o ID com a sessão correspondente, `token_usage_record.model`, `turn_context.effort` e somas de usage antes de registrar um evento run. Não enviar o resultado bruto a measure.py nem publicar IDs. Em interrupção, reconciliar também sessões que não chegaram a produzir linha.
- Saída 0 indica operação ou parecer ok. Ainda faltam os demais gates, inclusive usuário e proprietário. Saída 1 indica finding pendente ou bloqueio. Saída 2 indica entrada, processo ou resposta inválidos. Sem retentativa silenciosa, comunicação externa, escrita no produto, aceite ou integração. Resolver ambiguidade, dependência, causa entre áreas e revisão de escopo fora do lote.

### Matriz e fluxo

A classificação toma o máximo entre piso do tipo, risco, domínio, ferramentas, ambiguidade e dificuldade declarada. Uma falha eleva um nível até D5. Chamar modelo só para trabalho cognitivo real. A seleção é hipótese experimental.

| Nível | Caso e fluxo mínimo | Candidato inicial |
|---|---|---|
| D0 | Estado Git já autorizado, testes, métricas ou relatório mecânico. Usar comandos conhecidos, registrar saída e código de retorno. | Nenhum |
| D1 | Texto objetivo. Desenvolvedor confere diferença e significado. | Luna low |
| D2 | Correção delimitada. Reproduzir, corrigir e testar. Em UI, UX define estado antes do desenvolvedor. | Luna medium ou Sol medium em visual ou múltiplas ferramentas |
| D3 | Investigação ou funcionalidade convencional. Analista define necessidade, desenvolvedor verifica contrato e implementa quando aprovado. | Sol medium |
| D4 | Risco alto, integração de identidade ou motor. Incluir arquitetura nas features e revisão técnica independente. | Astra medium |
| D5 | Risco crítico. Exigir ensaio isolado, reversibilidade e revisão antes de qualquer ação autorizada. | Astra high, elevar só com evidência |
| Avaliação | QA técnico e experiência de usuário em sessões independentes. Imagens necessárias para veredito visual. | Sol medium no mínimo para QA, Terra medium para usuário visual |

Modelos completos e esforços estão em [flow.py](flow.py). `low/medium/high/critical` elevam o piso para 0/2/4/5. SQLite ou Stockfish em tarefas cognitivas impõem D3, visual D2 e ambiguidade complexa D4. D0 não promove execução a análise. Dividir interpretação em nova tarefa. Exemplo de operação autorizada em D0 é `git status --short`. Não passar nenhum texto da tarefa ao shell.

- Pendências bloqueiam. Ambiguidade simples indica Luna low só para classificar. Ambiguidade complexa ou recorrente indica Sol medium. Atualizar a tarefa com resultado justificado antes de encaminhar. Se alterar intenção, registrar decisão humana.
- Para cada papel, usar `--role` e verificar disponibilidade específica. A presença no catálogo não garante cota ou execução. Só o papel selecionado é conferido. Ausência de esforço/modelo bloqueia o pacote. Para outro executor, reavaliar explicitamente a matriz e registrar a diferença.
- Para troca de papel, avaliadores, retorno ao responsável e consulta Git, o plano fornece `checkpoint`. O operador confere aprovação já existente, escopo, critérios, fontes, dependências, SHA e evidência da etapa anterior. Repetir a chamada com `--release HASH` e, para papel cognitivo, `--pack`. O hash vincula entrada e etapa. **Não é autorização, assinatura nem controle de acesso.** Não realimentá-lo automaticamente. Mesmo com o hash, bloqueios de decisão, ambiguidade e dependência continuam. Proposta termina no gate do proprietário.
- Valide o commit real com `git rev-parse HEAD` e `git status --short` na árvore alvo. O roteador verifica apenas o formato da referência. Os exemplos apontam à versão das evidências de H0. No uso real, preparar pacote novo se mudar commit, diff, contrato ou aceite.
- Enviar só `body` do pacote. `--expect SHA256` recalcula e compara com a impressão anterior, incluindo rota, conteúdo e instrumentos. O orçamento experimental de 12 mil tokens é estimado por bytes UTF-8 divididos por três. Não truncar critérios. Dividir a tarefa ou abrir uma referência de cada vez. A janela real inclui outras instruções, ferramentas e resultados.
- Na primeira reprovação, registrar finding, enviar ao dono da causa com `failures=1` e `return_to`. Corrigir só a parte afetada, repetir a prova e reabrir os gates dependentes. Duas falhas bloqueiam o ciclo. Exigir hipótese ou instrumento novo antes de replanejar. Pedir intervenção só para bloqueio real, risco significativo ou decisão de produto.
- Em paralelo, permitir leituras sem conflito e avaliações cegas separadas. Serializar mesma árvore de escrita, banco ou portas. Para mudança pequena, usar um responsável e nenhuma reunião entre agentes. Não iniciar subagentes sem autorização.

## Contratos de passagem

Salvar registros curtos em JSON. IDs são estáveis na tarefa. Os campos abaixo são convenções para revisão humana, exceto entrada de flow.py e eventos de measure.py, validados pelos scripts. Os textos livres precisam de triagem de privacidade, relevância e independência.

| Registro | Campos e invariantes |
|---|---|
| Tarefa | `id, source, revision, goal, criteria[], kind, risk, domain`. Fonte #n ou SIGLA-n, commit de 40 hexadecimais, domínio do índice. Opcionais `difficulty` 0–5, `ambiguity` none/simple/complex, `tools[], pending[], instruments[], visual, independent, product_decision, failures, return_to`. Tipos e ferramentas aceitos em flow.py. |
| Critério | Um item textual único em criteria por ID, com condição inicial, ação, resultado observável, unidade, limite e caso negativo quando pertinente. Fonte canônica no requisito aprovado. |
| Estado e handoff | `task, revision, source_version, state, from, to, criteria_ids, evidence_ids, blockers, next, packet_sha256`. Estados proposta → pronta → execução → avaliação → aceita. Bloqueada preserva o ponto de retorno. Aceite só por autoridade indicada, separado de merge. |
| Seleção e escala | Plano JSON de flow.py com nível, fatores, falhas, etapas, gates, checkpoint e modelo/esforço do papel. Registrar `previous, requested, observed, cause, evidence_id` quando divergir. |
| Finding | `id, criterion, revision, severity, confidence, steps, expected, observed, evidence_id, owner`. Corrigir e revalidar antes de resolver. |
| Decisão | `id, area, status, owner, source, alternatives, reason, effect, supersedes, review_trigger`. Área produto, UX ou arquitetura. Para arquitetura, incluir contrato, migração e reversão. Proposta permanece fora dos requisitos até decisão explícita. |
| Evidência | `id, criterion, revision, environment, instrument, input_ref, observation, verdict, limits`. Veredito passou, parcial, falhou ou inconclusivo. Guardar links sanitizados, tipo real/simulado e tolerância. |
| Telemetria | Um evento JSON por linha conforme seção seguinte. Referenciar apenas o ID de evidência no handoff. |

### Independência e manutenção

Avaliação exige nova sessão sem herdar conversa, como subagente com histórico vazio ou `codex exec` sem resume/fork. Nunca simular independência alternando persona. Usar diretório novo e enviar só pacote neutro, insumos permitidos e acesso mínimo. Instrumentos locais são referências simples em docs/h0, frontend/e2e ou tests/fixtures. QA pode receber acesso ao código depois de formular contraexemplo. Usuário recebe perfil, objetivo e acesso à interface. Nenhum recebe justificativas do implementador. Revisar manualmente goal e criteria antes do envio, pois texto livre pode revelar o resultado. A ausência de histórico não isola o sistema de arquivos. Se não houver sessão separada, declarar lacuna.

O dono da mudança revisa índice e fontes ao mudar regra, API, design, dado, modelo ou versão de ferramenta. Substituir decisões no local original com referência à anterior. Atualizar estado ao fechar etapa. Rodar testes do índice, comparar digest, conferir manualmente a validade semântica. Não copiar requisitos entre papéis.

## Telemetria local opcional

`python3 .harness/measure.py ARQUIVO` lê uma sessão local completa desde o início até o corte escolhido ou a saída de **uma** chamada independente `codex exec --json` de um turno. Nunca concatenar sessões. Formato local interno sujeito a mudança. A ferramenta não descobre históricos, não exporta mensagens e não altera registros. Verificar alertas de reconciliação antes de usar os totais. Um formato desconhecido pode exigir revisão do adaptador.

`python3 .harness/measure.py --events ARQUIVO` agrupa um livro de eventos privado por papel, modelo e dificuldade. O exemplo abaixo usa valores **sintéticos**.

```jsonl
{"id":"e1","event":"operation","role":"orchestrator","model":"none","level":"D0","duration_ms":30}
{"id":"e2","event":"run","role":"analyst","model":"gpt-6.2-sol","level":"D3","session_id":"local-1","usage":{"input_tokens":900,"cached_input_tokens":500,"output_tokens":90,"reasoning_output_tokens":20}}
{"id":"e3","event":"escalation","role":"analyst","model":"gpt-6.2-sol","level":"D3","cause":"ambiguity"}
```

Eventos adicionais `handoff, finding, rework, intervention, accepted, regression`. Causas `ambiguity, failure, risk, capability, budget`. Cada registro tem ID único e duração opcional em ms, atribuída uma vez. Para run, uma sessão exclusiva por papel e tarefa com identificador local único e usage medido. Nunca imputar um total acumulado a outra etapa, somar chamadas já incluídas ou atribuir por rateio. Se o modelo ou esforço observado não estiver disponível, sinalizar à parte e não lançar consumo como observado. Uma operação D0 é trabalho de script, sem apontar economia hipotética. Registrar accepted uma vez por tarefa aceita. Contagens ausentes significam falta de registro. Comparar durações acumuladas separadamente do relógio de parede. Não publicar os arquivos de entrada.
