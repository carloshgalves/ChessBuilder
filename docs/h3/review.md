# H3.4 · Revisão da partida e desafio

[R1 e R2](../h1/estudo.md#r--rever-o-que-eu-poderia-ter-feito) · [Posição de teste P1](../auditoria-h0.md)

A biblioteca identifica a partida pelo nome acessível da ação. A revisão mantém tabuleiro, vez, contador e navegação juntos na primeira tela. A lista, o gráfico e o teclado selecionam meios-lances da mesma linha. O gráfico exibe pontos nas posições com avaliação disponível. Ao girar, nomes, ratings e relógios acompanham suas cores e o resultado segue a ordem brancas–pretas.

O foco abre na posição e na orientação da revisão. **Sair do modo foco** mostra o painel de análise e as ramificações criadas. **← Revisão** restaura a seleção pausada e o foco de teclado no acionador. Escape também retorna à revisão quando o foco foi aberto por ela.

O desafio pessoal de P1 abre após 3.Qh5, com pretas a jogar. A tentativa ativa entrega somente o histórico até essa posição e os lances legais. Depois de resolver ou pedir a solução, é possível conferir g6 e Qe7, voltar à partida de origem e avançar a 3...Nf6. A comparação nessa posição identifica 4.Qxf7# como o mate permitido em f7. O tabuleiro confirma o bispo branco em c4 protegendo a dama em f7. As ramificações legais ficam disponíveis durante a análise e o retorno à linha principal usa o mesmo ponto da partida.

## Reproduzir

Com dependências do projeto, Chromium do Playwright e Stockfish instalados, execute os comandos na raiz do projeto.

```sh
npm --prefix frontend run build
node frontend/h3/review.mjs
python -m pytest -q tests/test_review.py tests/test_replay_timing.py tests/test_training.py
```

O roteiro cria base temporária, inicia a API em porta efêmera e executa o Stockfish real. O teste de carregamento retém temporariamente uma requisição e depois deixa a requisição chegar à API. Os demais fluxos usam as respostas reais do serviço. A origem é PGN local, com partidas e relógios de teste. Capturas, árvore acessível e rastros ficam no diretório privado indicado na saída.

| Critério | Verificação |
| --- | --- |
| R1 · Primeira tela | Chromium em 1440 × 900 e 390 × 844. As 64 casas, vez, contador e controles adjacentes cabem sem rolagem nem sobreposição. Há verificações com o motor em análise, nomes longos e resposta retida. |
| R1 · Navegação e metadados | SAN, gráfico, teclado, toque, velocidade, pausa no crítico e foco. A seta de navegação avança um meio-lance. Relógios distintos acompanham a cor antes e depois de girar. O 10:00 inicial vem do controle 600+5 e não entra como tempo gasto. Lances sem relógio anotado exibem ausência. A partida sem avaliação tem zero pontos no gráfico. |
| R2 · Reconstrução | O desafio abre na FEN do meio-lance 5. Habilitar setas na revisão e barra no treino não expõe solução na tentativa ativa. O roteiro verifica a árvore acessível, o DOM e a resposta da API, rejeita g7–g4 sem mudar a posição, aceita g6 e Qe7 e exercita **Ver solução** por toque. |
| R2 · Revisão e persistência | Reabre a origem pela perspectiva das pretas, explora g6 como ramo, rejeita o ilegal e retorna ao tronco. Confere as FENs 6 e 7, o mate e o avanço desativado no fim. Compara o PGN, a análise e a fila e consulta a tentativa após reinício da API com navegador limpo. |

A verificação usa uma partida analisada e outra com metadados parciais ou ausentes. A evidência de usabilidade, compatibilidade com outros navegadores e variação entre respostas do motor é limitada a esse cenário.
