# H4 · Telemetria da continuação

Consumo por sessão de modelo em tokens. A entrada sem cache é a diferença entre entrada e cache. Compactações indicam eventos observados de recuperação de contexto. Entradas inicial e final incluem o contexto dessas chamadas, sem atribuir tokens específicos à recuperação. Sessões interrompidas com registros conciliados ficam explícitas. Capturas, builds, verificações Git e CI são operações de ferramenta.

| Lote e tarefa | Persona | Modelo observado | Tentativa | Cache | Entrada sem cache | Saída | Compactações | Entrada inicial → final | Retrabalho |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Exploração · Histórico e desempenho | Analista | gpt-6.2-sol · medium | 1 | 857.539 | 75.067 | 1.798 | 0 | 13.520 → 84.217 | — |
| Exploração · Material de estudo | Usuário | gpt-6.1-terra · medium | 1 | 266.961 | 17.622 | 1.686 | 0 | 12.128 → 25.513 | — |
| Exploração · Treino e repetição | Usuário | gpt-6.1-terra · medium | 1 | 1.320.370 | 47.791 | 3.096 | 0 | 12.073 → 55.604 | — |
| Exploração · Repertório, acervo e agenda | UX | gpt-6.1-terra · medium | 1 | 960.091 | 44.778 | 2.442 | 0 | 12.221 → 52.624 | — |
| Exploração · Revisão, motor e treinador | UX | gpt-6.1-terra · medium | 1 | 1.288.890 | 54.259 | 2.875 | 0 | 12.228 → 62.081 | — |
| Correção · Propósito pessoal | Desenvolvedor | gpt-6.2-sol · medium | 1 | 2.037.466 | 59.319 | 8.676 | 0 | 14.805 → 69.091 | 6 releituras reconhecidas |
| Exploração · Treino e repetição | Analista | gpt-6.2-sol · medium | 1 | 1.316.731 | 62.297 | 1.617 | 0 | 13.517 → 71.420 | — |
| Exploração · Material de estudo | UX | gpt-6.1-terra · medium | 1 | 569.013 | 27.602 | 2.390 | 0 | 12.275 → 35.463 | — |
| Exploração · Histórico e desempenho | Usuário | gpt-6.1-terra · medium | 1 | 511.259 | 24.046 | 1.937 | 0 | 12.080 → 34.729 | — |
| Exploração · Repertório, acervo e agenda | Analista | gpt-6.2-sol · medium | 1 | 764.225 | 52.733 | 2.141 | 0 | 13.506 → 61.886 | — |
| Exploração · Revisão, motor e treinador | Usuário | gpt-6.1-terra · medium | 1 | 735.571 | 35.612 | 2.249 | 0 | 12.075 → 46.280 | — |
| Correção · Painel, modelos e agenda | Desenvolvedor | gpt-6.2-sol · medium | 1 | 1.585.716 | 67.909 | 12.001 | 0 | 14.884 → 77.567 | 6 releituras reconhecidas |
| Exploração · Histórico e desempenho | UX | gpt-6.1-terra · medium | 1 | 358.350 | 18.812 | 1.578 | 0 | 12.235 → 29.510 | — |
| Exploração · Material de estudo | Analista | gpt-6.2-sol · medium | 1 | 1.537.108 | 64.718 | 1.860 | 0 | 13.568 → 73.820 | — |
| Exploração · Treino e repetição | UX | gpt-6.1-terra · medium | 1 | 966.509 | 36.449 | 2.582 | 0 | 12.226 → 47.099 | — |
| Correção · Retorno das jornadas | Desenvolvedor | gpt-6.2-sol · medium | 1 | 1.637.977 | 72.929 | 10.886 | 0 | 14.838 → 82.610 | 2 releituras reconhecidas |
| Exploração · Revisão, motor e treinador | Analista | gpt-6.2-sol · medium | 1 | 931.922 | 47.562 | 2.346 | 0 | 13.519 → 56.697 | — |
| Exploração · Repertório, acervo e agenda | Usuário | gpt-6.1-terra · medium | 1 | 599.047 | 30.902 | 1.836 | 0 | 12.066 → 41.588 | — |
| Reteste · Reteste interrompido de final | UX | gpt-6.1-terra · medium | 1 | 116.604 | 8.696 | 601 | 0 | 12.216 → 19.427 | Interrompida antes do parecer |
| Reteste · Material de estudo | UX | gpt-6.1-terra · medium | 1 | 97.873 | 6.543 | 464 | 0 | 12.278 → 17.277 | Interrompida antes do parecer |
| Reteste · Histórico e desempenho | Usuário | gpt-6.1-terra · medium | 1 | 112.102 | 6.947 | 507 | 0 | 12.071 → 17.678 | Interrompida antes do parecer |
| Reteste · Histórico e desempenho | QA | gpt-6.2-sol · medium | 1 | 70.979 | 10.893 | 200 | 0 | 13.469 → 20.097 | Interrompida antes do parecer |
| Reteste · Material de estudo | Usuário | gpt-6.1-terra · medium | 1 | 118.671 | 9.224 | 521 | 0 | 12.127 → 19.955 | Interrompida antes do parecer |
| Reteste · Perspectiva pessoal | QA | gpt-6.2-sol · medium | 1 | 1.048.217 | 39.941 | 2.419 | 0 | 13.444 → 49.058 | — |
| Reteste · Experiência desktop | UX | gpt-6.1-terra · medium | 1 | 185.036 | 22.039 | 880 | 0 | 12.201 → 29.948 | — |
| Reteste · Mesa de finais | UX | gpt-6.1-terra · medium | 1 | 281.571 | 20.494 | 1.226 | 0 | 12.193 → 28.388 | — |
| Reteste · Livro e autoria | Usuário | gpt-6.1-terra · medium | 1 | 435.913 | 26.519 | 1.671 | 0 | 12.087 → 34.395 | — |
| Reteste · Treinador e revisão | QA | gpt-6.2-sol · medium | 1 | 856.264 | 43.892 | 1.574 | 0 | 13.436 → 53.027 | — |
| Correção · Retorno do final | Desenvolvedor | gpt-6.2-sol · medium | 1 | 395.194 | 24.485 | 2.005 | 0 | 14.381 → 34.331 | 2 releituras reconhecidas |
| Correção · Ajuda de notação | Desenvolvedor | gpt-6-luna · low | 1 | 0 | 12.463 | 63 | 0 | 12.463 → 12.463 | — |
| Correção · Retomada do treinador | Desenvolvedor | gpt-6.2-sol · medium | 1 | 779.111 | 49.392 | 6.681 | 0 | 14.406 → 59.176 | 6 releituras reconhecidas |
| Correção · Larguras | Desenvolvedor | gpt-6.2-sol · medium | 1 | 483.629 | 30.005 | 3.162 | 0 | 14.413 → 39.902 | 1 releituras reconhecidas |
| Reteste · Largura móvel | UX | gpt-6.1-terra · medium | 1 | 269.407 | 24.244 | 1.312 | 0 | 12.201 → 32.138 | — |
| Reteste · Retomada independente | QA | gpt-6.2-sol · medium | 1 | 1.078.867 | 50.858 | 2.081 | 0 | 13.456 → 62.806 | — |

## Reconciliação por fase e papel

Totais em tokens. A coluna raciocínio já está contida em saída. Some cache, entrada sem cache e saída uma única vez.

| Fase e papel | Sessões | Entrada em cache | Entrada sem cache | Saída | Raciocínio na saída | Compactações | Releituras reconhecidas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Inicial · principal e coordenação, incluindo integração H3 | 1, trecho até o pedido de continuação | 39.185.190 | 220.127 | 58.954 | 12.105 | 0 | 7 |
| Inicial · delegadas | 13 | 10.126.584 | 492.171 | 41.091 | 4.941 | 0 | 4 |
| Continuação integral · principal e coordenação | 1, trecho após o pedido de continuação | 51.917.552 | 713.263 | 54.528 | 12.201 | 0 | 18 |
| Continuação integral · delegadas | 34 | 24.574.183 | 1.227.042 | 89.363 | 9.161 | 0 | 23 |
| Fechamento residual · principal e coordenação | 1, até o corte | 10.084.868 | 158.871 | 30.540 | 6.176 | 0 | 8 |
| Fechamento residual · delegadas | 3 | 1.255.774 | 90.650 | 5.502 | 536 | 0 | 8 |

A primeira linha inclui H3 porque a coordenação já estava em andamento quando começou a H4. O corte anteriormente publicado na [H4 inicial](../consumo.md) media 31.284.944 em cache, 206.986 sem cache e 53.136 de saída, incluindo 10.883 de raciocínio. Entre esse corte e o pedido de continuação houve mais 7.900.246 em cache, 13.141 sem cache e 5.818 de saída, incluindo 1.222 de raciocínio. Esse acréscimo já consta na primeira linha. A terceira linha usa o delta até o último registro conciliado da sessão original, em 21 de dezembro às 16:29 UTC. As duas linhas de coordenação são intervalos da mesma sessão.

As cinco tentativas interrompidas da continuação estão incluídas nas sessões delegadas. Somam 516.229 tokens em cache, 42.303 sem cache, 2.293 de saída e 15 de raciocínio. Na fase inicial houve uma tentativa que terminou com resposta recusada pelo esquema, já incluída no total delegado. Foram 12.299 de entrada sem cache e 18 de saída.

Releituras reconhecidas contam padrões identificáveis pelo instrumento em comandos registrados. O número não inclui toda reabertura de arquivo ou texto recuperado. O registro mostra eventos de compactação e volumes de entrada por chamada, sem identificar quantos tokens pertencem à recuperação de contexto. Cache informa reutilização de entrada e não é medida de recuperação. A atribuição do trecho inicial exclusivamente à H4 e os tokens atribuíveis a cada releitura permanecem indeterminados.

No fechamento residual, a coordenação tem corte em 2026-12-21 16:49:19 UTC, o último ponto conciliado usado nesta publicação. A publicação e a espera da CI depois desse corte ficam fora do total. As três delegações do recorte chegaram a resposta registrada. A primeira passagem visual examinou a base e a segunda conferiu as capturas corrigidas. A consulta Luna não produziu totais conciliados. A coordenação reconciliou as tabelas com os registros locais.
