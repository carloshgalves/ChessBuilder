# H1 v1 · Do primeiro acesso ao histórico confiável

[Matriz, prioridades e evidências](../h1.md) · [Plano de H2](h2.md)

Em cada jornada, usar base nova, conferir o estado na tela, na API e no SQLite, reiniciar a API sobre a mesma base e abrir outro navegador. Repetir as consultas e comparar chaves e valores. Uma leitura em cache não prova persistência. Para falhas, guardar também o estado imediatamente anterior. As políticas indicadas como propostas aguardam decisão.

## A · Conectar minhas contas e importar minhas partidas

**A1 · Descoberta.** Sem contas, testar separadamente Chess.com e Lichess. Buscar um usuário inexistente com 404 definitivo na fonte de partidas. Exibir origem, nome, motivo em português e como corrigir. Após recarregar e reiniciar, exigir zero contas, vínculos, cursores, opções em Objetivos e candidatos à sincronização automática. Um 429, timeout ou 503 deve oferecer nova tentativa limitada, respeitar a espera da fonte e não declarar inexistência. Falha só na consulta de rating não invalida histórico confirmado. Conta válida com zero partidas aparece uma vez, vazia, com rating desconhecido se ausente. Uma conta já conhecida conserva ID, histórico e último avanço seguro mesmo diante de 404. Nenhuma limpeza automática de registros legados.

**A2 · Duas perspectivas.** Por plataforma, importar A, depois B. X é uma rápida terminada com A de brancas, B de pretas e vitória de A. Y é A de pretas contra C. Repetir com caixa diferente no nome e inverter a ordem numa base nova. X e Y têm IDs externos distintos. Contar duas partidas, três pares conta–partida, uma vitória de A e uma derrota de B em X. Filtrar por conta e cor na biblioteca, painel, prévia e fila. A + pretas devolve Y, B + brancas devolve zero. Sem filtro X entra uma vez pela perspectiva primária da primeira importação. Para o painel usar jogos com pelo menos 11 meios-lances. Repetir o ID externo em outra plataforma deve criar outra partida. Mesmo apelido em duas fontes não une identidades. Uma importação em paralelo com a automática converge para as mesmas chaves.

**A3 · Retomar.** Salvar X e uma análise vinculada. Interromper antes de Y e repetir a parte sobreposta. No Chess.com deixar um arquivo mensal incompleto entre dois completos. No Lichess interromper o fluxo em ordem decrescente com Y mais antiga que a margem de releitura. Comparar com importação limpa. Nenhum trecho incompleto marcado concluído, nenhum avanço que exclua Y, nenhum jogo perdido. Conferir ID interno de X, pares de cores, PGN, job, avaliações e tentativas antes da falha, após reinício e após nova sincronização. Uma terceira execução adiciona zero e não recria X. Comparar cursor por fonte e intervalo coberto, sem exigir marcadores iguais entre provedores. Repetir com registro inválido no meio e erro recuperável explícito. Em cópia de esquema antigo, vincular apenas correspondências inequívocas, repetir migração sem duplicar e verificar reversão em outra cópia.

**A4 · PGN local.** Importar [P1 e P2 da H0](../auditoria-h0.md#como-reproduzir-e-interpretar-a-evidência) como Aluno de pretas. Esperar duas partidas, respectivamente 7 e 24 meios-lances. Reenviar P1 e depois PGN com SAN ilegal. Uma existente, zero novas, erro localizado, nenhuma linha parcial. Repetir com partida presencial válida sem relógio, rating ou conta e com FEN inicial não padrão. Reabrir e exportar preservando cor conhecida, posição, variantes legais, resultado declarado e ausências. Separar partidas por correspondência excluídas da análise atual e quantificar a exclusão.

## B · Encontrar uma partida no dia certo

**B1 · Precisão.** Usar P1 com apenas Date igual a 2026.12.01. Em America/Sao_Paulo e UTC buscar de 01/12 até 01/12 inclusive, abrir revisão e voltar. Exigir uma ocorrência em 01/12 e zero em 30/11. Lista, revisão, recortes de relatório elegíveis e exportação concordam no dia, sem horário inventado. P1 continua fora do painel por duração. Repetir ali com partida longa. Data ausente ou parcial não entra por imputação num intervalo diário. Preservar informação original e marcar precisão insuficiente.

**B2 · Instante, política proposta.** Em outra partida usar UTCDate e UTCTime explícitos de 01/12/2026 00h00 UTC. Exigir 30/11 às 21h em São Paulo e 01/12 às 00h em UTC, filtros no mesmo fuso da exibição e instante original intacto após alternar. Exercitar as duas bordas locais do dia e o primeiro instante do dia seguinte. Meia-noite verdadeira não autoriza reclassificar registros legados como data civil. Sem prova de precisão, conservar o original e sinalizar incerteza.

## C · Preparar a competição e reencontrar minha ficha

**C1 · Calendário, política proposta.** Cadastrar Aberto H0 de 01 a 03/02/2027. Marcar inscrição com nota “levar relógio” e vínculo ao torneio local. Criar também compromisso avulso homônimo até 03, como interessado. Alterar o fim na origem para 04. Exigir 04 em cadastro, detalhe e agenda vinculada, 03 no avulso. O vínculo acompanha datas civis inclusivas. Preferência, nota e ID da entrada continuam locais. Filtrar por estado e recarregar.

**C2 · Falha e legado.** Rejeitar fim anterior ao início, origem inexistente e duas origens simultâneas. Simular interrupção durante edição. Após reabrir só vale o par completo anterior ou posterior, nenhuma combinação mista. Conferir IDs de ambas as linhas e a chave do vínculo. Depois de rejeição, nova edição válida para 05 deve alcançar só a entrada vinculada. Legado divergente requer confirmação antes de alinhar ou desvincular. Não inferir vínculo pelo nome nem copiar datas de uma fonte pública incompleta. Com título longo, inclusive 200 caracteres no calendário, todo controle permanece acessível sem rolagem horizontal em 390 e 1440 px.

**C3 · Identidade competitiva.** Cadastrar IDs FIDE e CBX distintos e as contas de A2. Importar evento Chess-Results com dois homônimos, selecionar por ID, abrir ficha, registrar empate local de 0,5 e reiniciar. Atualizar com número inicial alterado. Mesmo evento, mesma pessoa, ficha e rodada preservadas. Sem ID inequívoco pedir confirmação, sem herdar seleção alheia. Vínculo declarado não comprova homologação. Verificar órgão, origem, modalidade, período e distinção entre rating de entrada, projeção e oficial. Ausência não vira zero. Na data de início bloquear preparação prévia, manter registro e revisão posterior, sem assistência durante o jogo.

**C4 · Série oficial pendente.** Para um ID autorizado, confrontar dois períodos e modalidades de referência, incluindo paginação, página repetida, lacuna e falha da fonte. Conservar último valor confirmado com data e aviso de desatualização. Rejeitar ID divergente e não inferir rating por resultado. Link, consulta atual e cadastro manual não comprovam série histórica. Separar teste offline da homologação com registro oficial datado. Sem fonte autorizada, declarar inconclusivo.

## F · Estudar uma edição sem misturar fases

**F1 · Recontagem.** Instalar só o [pacote de 1950](../../chessbuilder/event_seeds/Candidates1950.json) numa cópia vazia. Contar cada resultado PGN uma vez, vitória 1, empate ½ para cada e derrota 0. Conferir os totais independentemente da estatística pré-calculada.

| Recorte | Partidas únicas | Bronstein | Boleslavsky |
| --- | ---: | ---: | ---: |
| Torneio principal, Budapeste | 90 | 12/18 | 12/18 |
| Desempate, Moscou | 14 | 7,5/14 | 6,5/14 |
| Inventário da edição | 104 | sem classificação conjunta | sem classificação conjunta |

**F2 · Navegação entre fases.** Em cada fase, abrir classificação, confronto direto, rodada 1 e partida. Voltar à mesma fase e seleção. Tabela cruzada, filtros, pontos e denominadores devem refletir apenas aquela fase. Interseção vazia, união de 104 IDs, PGNs e proveniência preservados após reinício, reindexação e segunda instalação. Não alterar jogos pessoais ou suas análises. A igualdade de contagem sozinha não valida estatísticas em cache.

**F3 · Ambiguidade.** Repetir com fases no mesmo local, rótulos de rodada repetidos, edição distinta no mesmo ano e registro sem fase comprovada. Exigir identificação por edição e fase sustentada pela fonte. Local sozinho não é chave universal. Manter o duvidoso no inventário com pendência visível, fora de placares definitivos. Duplicata não pontua duas vezes. Resultado indeterminado não vira empate. Preservar classificação oficial separada do cálculo local. Verificar ordenação natural 2 antes de 10 com datas incompletas e regressão em evento sem desempate.
