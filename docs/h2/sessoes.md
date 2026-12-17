# Uso independente e telemetria

[Resultados](../h2.md) · [Como repetir](operacao.md)

## O que foi descoberto sem pistas

Os três despachos partiram de diretórios vazios, sem conversa herdada. Receberam objetivo, papel, regras comuns e acesso a uma única ferramenta de interface. O PGN era uma entrada da tarefa. Não receberam uma resposta de xadrez, descrição de falhas, código ou plano de correção. São simulações por IA. As capturas selecionadas abaixo contêm somente a fixture. Os bancos, logs e traces ficam fora do Git.

**U2 · H2-user, E1/A4 e E5/R1, 950e808.** O intermediário de rápidas de nível 1600 tinha 20 minutos para importar e rever a derrota como Aluno e encontrar um treino. Em 14 ações observou a página, abriu Importar, colou o PGN e preencheu o nome. O envio criou uma partida. Abriu Partidas, entrou por Sem análise, selecionou 3.Qh5, pediu Stockfish e atualizou. Girou, clicou 3…Nf6, consultou Diagnóstico e escolheu g6 Qd1. A árvore no último passo contém 7/7 avaliações e o tabuleiro mudou para a posição após 3…g6, com peão em g6, cavalo ainda em g8 e brancas na vez. Não houve rota recusada.

| [Passo 12 · lance jogado](12.png) | [Passo 14 · variante escolhida](14.png) |
|---|---|
| ![Aluno seleciona Nf6 com análise parcial](12.png) | ![Aluno abre g6 no diagnóstico após concluir a análise](14.png) |

O avaliador identificou a ameaça conjunta de dama e bispo em f7 e propôs treinar a escolha defensiva antes de desenvolver uma peça. Notou o dia diferente do PGN e 0/7 tempos disponíveis. Achou que a hipótese de garfo poderia distrair da ameaça de mate. A página qualifica o garfo como hipótese estrutural. É um sinal pedagógico a testar, sem prova de explicação errada. O corte do tabuleiro durante a análise é visível nas imagens e não apareceu no parecer. Por isso a prova de geometria continua necessária. O sucesso no exercício foi conferido separadamente pelo script H2-P1.

**Q1 · H2-qa, E1/A4 e E5/R1, produto fd25a73.** Em 24 ações o QA repetiu o envio, encontrou uma existente, selecionou Qh5 e girou. Saiu pela biblioteca, reiniciou a aplicação no passo 18 e reencontrou uma linha com data civil 01/12. Voltou a Qh5 e teve de girar novamente. Relatou que esperava retomar a orientação e o ponto de estudo. O passo 20 ainda mostrava carregamento e o 21 já era uma nova seleção. A perda exata do meio-lance permanece inconclusiva. É uma expectativa de uso distinta do retorno de foco exigido em R1.

**U1 · H2-user, E1/A4 e E5/R1, produto fd25a73.** Primeiras 14 ações também chegaram ao diagnóstico de mate e identificaram a data incorreta. U1 e Q1 usaram versões preliminares do instrumento. O acesso a variantes falhou porque o próprio filtro negava explore/position e explorer/position. O primeiro validador também recusou a representação interna tool_call/exec da CLI depois de concluídas as interações. Os eventos MCP, as mudanças de estado e o consumo foram conferidos separadamente. O adaptador passou a reconhecer o invólucro da CLI e as operações locais de estudo, mantendo a recusa a execução de comandos do sistema. U2 é a demonstração com o instrumento consolidado. Não atribuir o erro de rede ao produto.

A descoberta da data foi independente para os avaliadores e reprodução de H0 na contagem da equipe. Contas, fases históricas, amostras e ligação de calendário foram procuradas deliberadamente pela automação. A troca de homônimos, a sensibilidade à ordem em A2 e o foco não devolvido são novos contraexemplos dirigidos. Os avaliadores não descobriram sozinhos todos esses problemas.

## Corte de consumo

Dados do measure.py local. Entrada sem cache é a diferença entre entrada total e cache. Raciocínio é parte da saída. Um mesmo turno pode reutilizar o mesmo contexto muitas vezes. Não interpretar o total como tamanho do prompt inicial ou como desperdício. Modelos e esforços conferidos nos registros locais. Contadores individuais e acumulados conciliados no corte.

| Tarefa | Modelo e esforço | Entrada sem cache | Entrada em cache | Saída | Raciocínio | Segundos |
|---|---|---:|---:|---:|---:|---:|
| Principal H1 #90 + H2 E1–E7 | Astra 6.3 high | 160.127 | 8.968.894 | 34.636 | 2.203 | 1.291,239 |
| U1 | Terra 6.1 medium | 31.211 | 368.643 | 1.353 | 8 | 54,580 |
| Q1 | Sol 6.2 medium | 45.016 | 830.089 | 1.334 | 87 | 81,617 |
| U2 | Terra 6.1 medium | 33.479 | 386.716 | 1.413 | 0 | 57,638 |

Principal de 02h35min17,131 a 02h56min48,370 UTC de 17/12/2026, até antes do fechamento dos documentos, publicação e CI. Revisões d2e9257 → b046735 → fd25a73 → 950e808. Sem rateio entre H1, H2 e coordenação. Em 82 menções de leitura detectadas, 31 repetidas, zero compactações no corte. Consultas sem leitura de arquivo detectada pela heurística. A reobservação de telas após uma ação é necessária para avaliar mudanças. Durações das consultas são de sessão. U1 e Q1 se sobrepuseram. U2 levou 60,655 s incluindo inicialização e fechamento do processo.

Três passagens para avaliadores e três devoluções. Nenhum supervisor delegado ou consulta de modelo para controlar a fila do motor. Uma autorização humana inicial, nenhuma intervenção adicional. Zero tentativas de correção do produto. Dois ciclos de ajuste da interação até U2, incluindo liberação das peças estáticas antes de U1, depois o filtro e o validador. Na instrumentação de aceitação foram corrigidos três erros de oráculo ou formato durante desenvolvimento (resposta PGN, movimento estruturado do bot e limite de Hoeffding com uma partida). Nenhum desses erros conta como defeito do produto.

Na matriz, cinco reproduções da base (A, os dois casos B, C e D), um problema visual de enquadramento já documentado e três contraexemplos novos. Os dois sinais exploratórios de retomada e distração pedagógica ficam fora dessa contagem. As 81 comparações exercitaram 25 critérios e três complementares. Não há custo por aceite ou evidência de economia em relação a H1. A sessão principal ainda concentra o consumo. Para novas rodadas usar a matriz agregada e abrir o material extenso apenas no passo divergente.
