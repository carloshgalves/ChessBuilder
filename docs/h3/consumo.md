# H3 · Consumo por sessão

Corte solicitado em 2026-12-18T23:18:43.357135+00:00 (UTC).

| Lote | Tarefa | Persona | Modelo observado | Esforço observado | Dificuldade registrada | Critérios | Tentativa | Entrada cache | Entrada sem cache | Saída | Raciocínio | Duração (s) | Conciliação | Leituras repetidas/menções |
|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|
| H3 | Coordenação · 17/12 | Orquestrador | Astra 6.3 | high | D4 | H3.1–4 | Inicial | 11.274.020 | 144.418 | 23.502 | 2.230 | 2.398,690 | sim / sim | 12/56 |
| H3 | Coordenação · 18/12 | Orquestrador | Astra 6.3 | medium | D4 | H3.1–4 e fechamento | Retomada | 18.179.657 | 199.596 | 16.176 | 1.178 | ≥613,393 | sim / diverge | 7/23 |
| H3.1 | Identidade e competição | Desenvolvedor | Astra 6.3 | medium | D4 | A1, A2, C3 | 1ª | 6.106.104 | 102.617 | 20.133 | 1.122 | 741,172 | sim / sim | 34/73 |
| H3.2 | Dias, instantes e agenda | Desenvolvedor | Astra 6.3 | medium | D4 | B1, B2, C1, C2 | 1ª | 2.225.519 | 54.564 | 11.897 | 543 | 456,789 | sim / sim | 5/23 |
| H3.3 | Fases e amostras | Desenvolvedor | Astra 6.3 | medium | D4 | F1, F2, F3, M3 | 1ª | 2.962.885 | 65.895 | 13.111 | 539 | 602,186 | sim / sim | 11/26 |
| H3 | Ajuste do README | Desenvolvedor | Luna 6 | low | D1 | README | 1ª | 0 | 12.061 | 58 | 0 | 2,443 | sim / sim | 0/0 |
| H3.4 | Revisão e variantes | Desenvolvedor | Sol 6.2 | medium | D3 | R1, R2 | 1ª | 3.119.798 | 86.475 | 13.227 | 2.145 | ≥1.620,746 | sim / diverge | 12/24 |
| H3.1–3 | Integridade | QA | Astra 6.3 | medium | D4 | A1, A2, C3, B1, B2, C1, C2, F1, F2, F3, M3 | 1ª | 401.887 | 19.894 | 3.213 | 85 | 1.489,954 | sim / sim | 0/4 |
| H3.4 | Recuperação da revisão | Desenvolvedor | Sol 6.2 | high | D3 | R1, R2 | 2ª | 2.527.961 | 93.527 | 13.731 | 3.729 | 389,529 | sim / sim | 4/24 |
| H3 | Telemetria | Analista | Sol 6.2 | medium | D3 | Consumo e conciliação | 1ª | 518.044 | 31.936 | 9.379 | 1.321 | 225,485 | sim / sim | 2/11 |
| H3.1–3 | Retomada da integridade | QA | Astra 6.3 | medium | D4 | A1, A2, C3, B1, B2, C1, C2, F1, F2, F3, M3 | 2ª | 431.251 | 23.883 | 4.431 | 59 | 142,691 | sim / sim | 0/2 |
| H3.3 | Correção da republicação por fase | Desenvolvedor | Sol 6.2 | medium | D3 | F3 | 2ª | 2.111.703 | 61.620 | 11.518 | 2.632 | 328,099 | sim / sim | 0/18 |
| H3.1 | Contraprova de homônimos | QA | Astra 6.3 | medium | D4 | C3 | 1ª | 297.247 | 16.576 | 3.122 | 27 | 133,814 | sim / sim | 2/7 |
| H3.3 | Concordância no inventário | Desenvolvedor | Luna 6 | low | D1 | F3 | 1ª | 80.341 | 6.305 | 569 | 0 | 20,606 | sim / sim | 0/1 |
| H3 | Missão de usuário do harness | Usuário | Terra 6.1 | medium | D2 | A4, R1 (pacote padrão) | 1ª | 503.155 | 28.221 | 1.830 | 8 | 79,449 | sim / sim | 0/0 |
| H3 | Missão de QA do harness | QA | Sol 6.2 | medium | D2 | A4, R1 (pacote padrão) | 1ª | 570.348 | 42.428 | 1.417 | 30 | 74,296 | sim / sim | 0/0 |

Os valores são tokens. A entrada sem cache é a diferença entre a entrada total e a entrada em cache. O raciocínio integra a saída. A conciliação compara incrementos / registros individuais com o acumulado, quando a fonte permite. As leituras são menções em comandos reconhecidos pela heurística do harness. Repetições contam dentro da linha. — indica dado indisponível ou execução sem registro fornecido.

A duração usa o valor informado pela sessão concluída. O limite ≥ usa do início até o último registro de uso quando falta encerramento. As delegações e as avaliações Terra e Sol rodaram em paralelo. As durações de linha se sobrepõem e a soma não representa o tempo decorrido. A dificuldade é a registrada no despacho ou pacote, quando conhecida. O esforço e o modelo só aparecem quando o registro os confirma. Consultas CLI sem metadados de modelo, esforço ou duração deixam esses campos em branco.

Quando os registros individuais divergem do acumulado, a tabela usa o acumulado confirmado pelos incrementos. Diferença entre registros individuais e acumulado, em tokens totais (Coordenação · 18/12 (+203.323), Revisão e variantes (+96.236)).

A pausa do ambiente entre os turnos da coordenação durou 85.708,126 s. Ela fica fora da duração de trabalho. A retomada usa a diferença medida entre dois acumulados da mesma sessão. A primeira tentativa de H3.4 ficou sem evento de encerramento no registro. Seu intervalo é o que a telemetria consegue observar.

## Comparação com H2

A coordenação de H3 em 17/12 registrou 144.418 tokens de entrada sem cache, 11.274.020 em cache e 23.502 de saída. A sessão principal da H2, que também incluía H1 #90, registrou 160.127 sem cache, 8.968.894 em cache, 34.636 de saída e 1.291,239 s. A H2 documentou 31 repetições em 82 menções de leitura nessa sessão. As consultas independentes de H2 foram U1 e U2 com Terra medium e Q1 com Sol medium.

H2 e H3 abrangeram trabalhos, recortes e condições de despacho diferentes. Os totais observados não medem economia, custo por critério ou efeito causal de modelo, rota ou cache. O consumo de cada sessão compartilhada fica na própria linha.

## Unidade de comparação

No corte acima, a soma das linhas é 52.447.250 tokens e pelo menos 9.319 segundos de sessões acumuladas. Para as nove causas que explicam as falhas da H2, isso equivale a **5.827.472 tokens e pelo menos 1.035 segundos de sessão por causa corrigida**. É uma média da etapa, incluindo validação, retomada, integração e achados adicionais. Não estima tempo de calendário nem atribui uma fração do consumo a cada defeito. O aceite humano de H3 ainda não ocorreu. O custo por critério aceito permanece indisponível.

O roteiro de H0.1 encaminhou risco de integridade e motores ao Astra, implementação convencional ao Sol, texto ao Luna e exploração visual ao Terra. Os papéis de Arquiteto e Desenvolvedor compartilharam as sessões dos três primeiros lotes. O Analista também atuou no terceiro e o Designer no quarto. As consultas de QA e de usuário receberam sessões independentes. A CLI textual trabalha em leitura. Agentes nativos escreveram em cópias isoladas, com integração por commit. Os testes e os cálculos rodaram por scripts sem modelo. A supervisão principal ainda concentrou leitura e integração, com repetição de trechos após conflitos e recuperação do ambiente.

As 14 linhas além da coordenação incluem a retomada da implementação e do QA após perda das cópias temporárias. Houve passagem dos quatro lotes aos responsáveis, duas missões de navegador e contraprovas de integridade. O caso dos homônimos voltou para correção D4 e reteste independente. A indisponibilidade da edição com partida adicional voltou ao Sol. A recuperação do trabalho de interface elevou o esforço de medium a high dentro do Sol. O coordenador também tratou a divergência de fuso na fila. O proprietário autorizou H2, iniciou H3 e reforçou as diretrizes na retomada. Houve autorizações operacionais de ambiente. Não há contagem confiável de cliques de autorização nem rateio por papel ou por tentativa dentro de uma única sessão.
