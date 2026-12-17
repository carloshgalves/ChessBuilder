# H1 v1 · Da partida ao próximo treino

[Matriz e situação atual](../h1.md) · [Condições de dados](dados.md) · [Provas em H2](h2.md)

Percurso principal do enxadrista de rápidas com 20 minutos disponíveis. Importar P1 e P2 como em A4. Usar Aluno de pretas, relógio de teste em 03/12/2026 ao meio-dia em São Paulo e histórico pessoal separado do acervo. Repetir a partir de base vazia para testar falta de evidência. Guardar IDs de partida, análise, posição, exercício e tentativa durante todo o percurso. Em cada etapa persistente, comparar as mesmas consultas após reinício com navegador novo.

## M · Analisar e entender o relatório

**M1 · Fila.** Selecionar P1 por conta aplicável ou origem PGN, período e ritmo. Prévia não altera banco. Solicitar análise duas vezes com configuração idêntica. Esperar um job lógico, progresso de 0 a 7 meios-lances distintos e reabertura com 7/7. Interromper com três gravados, verificar 3/7 parcial, retomar sem perder os três nem pular lacuna. Repetir pausa e cancelamento com outro job em paralelo, distinguindo controle global do individual. Uma configuração ou política de busca diferente mantém resultados separados. A paginação por conta e estado não repete IDs sob ordem estável. Repetir numa histórica sem contaminar o painel pessoal.

**M2 · Disponibilidade.** Sem motor, navegar por SAN, exportar PGN pessoal, consultar análises gravadas e explicar como prosseguir. Sem avaliações válidas, exibir ausência, sem zero fictício, precisão ou tática inventada. Falha no processo deve permitir recuperação. Com Stockfish real, registrar versão, parâmetros, recursos, perspectiva e variante legal. Exigir o mate de P1 e cobertura, sem fixar cp, ordem de MultiPV ou duração de outro equipamento.

**M3 · Amostras independentes.** Injetar avaliações controladas na perspectiva de quem move. Na ordem dos lances de cada cor, usar perdas em centipeões (cp) abaixo. A transição para mate tem avaliação válida, sem diferença em cp. Contar por cor e por métrica.

| Cor | Perdas em cp | Analisados | ACPL com cobertura |
| --- | --- | ---: | --- |
| Pretas | 0, 25, mate permitido | 3/3 | 12,50 cp em 2/3 |
| Brancas | 0, 39, 56, mate executado | 4/4 | 31,67 cp em 3/4 |

Mostrar mate à parte, ligado ao lance. Aceitar arredondamento a uma decimal na tela. Em subamostra só com mate, ACPL indisponível com 0 elegíveis. Remover uma avaliação deve diminuir cobertura. Verificar precisão com versão da fórmula, por exemplo perda nula dá 100%. Para expectativa, WDL (vitórias, empates, derrotas) de (6,2,2) para (3,2,5) implica perda de 0,30 ponto. Sem WDL não entra nessa média. Somar classes só entre lances classificáveis. Reabrir o mesmo job, conferir cada amostra e o detalhe que a originou.

**M4 · Retrospectiva.** Com os dois PGNs de A4, biblioteca com dois, visão geral com um elegível, vitória de pretas e rating 1600 em P2. Tornar explícito o corte de 11 meios-lances e testar 10 e 11. Separar plataforma, conta, cor, ritmo e período, comparar janelas não sobrepostas. Sem relógio ou rating, informar cobertura e excluir apenas da métrica afetada. Tempo anterior à decisão e gasto no lance são diferentes. Com 60 s antes e 55 s depois de receber 5 s de incremento, o gasto é 10 s. Selecionar cartão ou ponto pelo teclado e pelo mouse, abrir partida correta e voltar aos filtros. O histórico de 1950 não altera a retrospectiva.

## R · Rever o que eu poderia ter feito

**R1 · Navegar.** Abrir P1 por ação com nome acessível que identifique a partida. Em 1440 × 900 e 390 × 844, sem rolagem inicial, exigir todas as 64 casas, vez, contador e controles anterior e seguinte visíveis e sem sobreposição. Conferir também carregamento e texto longo. Em revisão comum usar SAN, gráfico, teclado, toque, reprodução, velocidade, pausa no crítico, início e fim. Um avanço manual muda um meio-lance. SAN selecionada, gráfico quando disponível, relógio, destaque e tabuleiro apontam ao mesmo estado. Gráfico sem avaliação não inventa ponto. Inverter muda o canto inferior esquerdo de a1 para h8, mantendo vez e posição. Entrar e sair do foco preserva orientação, seleção e pausa e devolve foco de teclado ao acionador.

**R2 · Reconstruir antes de revelar.** Distinguir o desafio da revisão com solução aberta. Usar as posições abaixo como oráculo, inclusive ao rever a partir da outra cor. O último campo da FEN identifica o número do lance.

| Meio-lance concluído | Estado e ação | FEN |
| --- | --- | --- |
| 5 | Após 3.Qh5, pretas devem prevenir a ameaça a f7 | `r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3` |
| 6 | Após 3...Nf6, cavalo de g8 em f6, brancas jogam | `r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4` |
| 7 | 4.Qxf7# com proteção do bispo c4, fim, avanço inativo | `r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4` |

No desafio defensivo parar em 5, antes do erro. Ocultar continuação, seta, PV, comentário, barra reveladora e texto acessível equivalente até tentativa ou pedido explícito. Após revelar, comparar 3...g6 com o erro, admitir alternativas validadas pelo contexto e explicar a ameaça. Explorar ramo legal, rejeitar ilegal sem mudar posição, voltar ao tronco e ao próximo crítico. Preservar PGN, avaliações, fila e preferência de setas ao reabrir. Nunca deixar a preferência revelar a solução do desafio. Em partida sem críticos explicar o motivo e oferecer revisão livre.

**R3 · Procurar posições.** No explorador pessoal, P1 e P2 dão duas partidas iniciais e 100% de 1.e4. Em base separada, buscar após 1.Nf3 d5 2.d4 Nf6 e 1.d4 Nf6 2.Nf3 d5. Ambas convergem para duas partidas, mesmo com contadores diferentes. Após 1.e4 a6 2.e5 d5, a posição com captura legal em d6 deve diferir daquela sem esse direito. Vez e roque também distinguem posições. Repetição numa partida não duplica frequência. Reconstruir índice e conferir mesmas contagens. Em P2 sem tags, distinguir abertura desconhecida de classificação por fonte. **Proposta** de sugerir Caro-Kann do Avanço pelo catálogo, com linha, profundidade e origem, sem sobrescrever tags ou atribuir a vitória à abertura.

## T · Transformar erro em prática e medir evolução

**T1 · Diagnóstico.** Partir de P1. O lance 3...Nf6 evidencia uma defesa omitida. Um caso não autoriza rotular o jogador. Abrir o exemplo a partir do tema, com partida, meio-lance, evidência legal, fase, lado e cobertura. Procurar também defesas bem-sucedidas. Em conjunto controlado de oito oportunidades testemunhadas do mesmo tema, fase e ritmo, duas falhas dão 25%, com intervalo de Wilson de 95% e amostra visível. Duplicar rótulo no mesmo jogo, meio-lance e tema não aumenta o denominador. Sete observações recebem suporte limitado. Hipótese estrutural sem variante demonstrável não conta como falha causal. Distinguir observações de partidas de acertos em exercícios. Sem histórico, informar falta de amostra e permitir definir objetivo e disponibilidade.

**T2 · Planejar.** Salvar rápidas, fuso, 20 minutos hoje, descanso amanhã e meta FIDE rápida 1600 → 1900. Conferir fontes da meta, sem converter rating de exercício em força competitiva. Prévia de uma e quatro semanas não cria sessão. Com os mesmos dados e data, repetir e comparar alocação e motivos. Soma dos blocos e saldo não ultrapassa 20 minutos. Sem exercício elegível, indicar como obter material e permitir recalcular depois. Descanso não cria dívida e dia futuro não inicia. Iniciar hoje, registrar uma tentativa, mudar preferências e reabrir. Preservar sessão iniciada, itens e progresso. Diferenciar minutos planejados, itens efetivamente praticados e blocos sem execução comprovada.

**T3 · Treinar.** Com a análise profunda elegível de P1, gerar duas vezes. Para uma simulação que fixe os dois casos elegíveis observados na H0, esperar duas posições e zero novas na repetição. Identificar defesa das pretas em 5 e mate das brancas em 6, sem imputar a decisão do adversário ao Aluno. Com outro motor exigir evidência para cada posição e motivo para exclusões. Filtrar conta e ritmo. Tentar lance ilegal, erro legal, dica e nova tentativa. Persistir o erro inicial, ajuda, duração, posição, lado, alternativa aceita e resultado. Retomar lote e sessão interrompidos sem duplicar. Abrir partida de origem no ponto correto. Sem análise suficiente, informar gerados, ignorados e erros e o próximo passo. Nenhuma solução fabricada.

**T4 · Revisar.** Criar coleção fixa com os dois itens. Interromper depois de um, reabrir e completar. Segundo ciclo conserva IDs e ordem configurada, nova tentativa por item, histórico anterior intacto. Um acerto direto e outro após dica dão 1/2 sem ajuda. Cronometrar ciclos separadamente. Na fila individual interval-v1, falhar em item isolado e consultar imediatamente antes e no vencimento de seis horas. Só a segunda consulta deve oferecê-lo como vencido. Reprocessar sem duplicação. Distinguir repetição do conjunto, revisão vencida e retenção observada após pelo menos três dias.

**T5 · Acompanhar.** Comparar 7, 28 e 90 dias, separando adesão (dias concluídos/dias previstos), primeira tentativa sem dica, repetição, retenção tardia e aplicação em partidas. Mostrar contagens e ausências. Para aplicação, comparar janelas de 30 dias antes e depois do primeiro sucesso sem ajuda no tema e fase, por ritmo. Excluir o mesmo dia e partidas de origem. Calcular a taxa de falhas em cada partida e depois a média por partida. Cem meios-lances num único jogo de cada lado continuam insuficientes. Exigir pelo menos oito jogos e oito oportunidades por janela. Se o intervalo de 95% da diferença incluir zero, registrar inconclusivo. Conferir também o caso controlado de 40 jogos com falha antes e 40 sem falha depois, uma oportunidade por jogo. A melhora observada não prova causa. Reabrir o relatório com o mesmo corte e rastrear até as partidas.
