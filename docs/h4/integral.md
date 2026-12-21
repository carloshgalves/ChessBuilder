# H4 · Reconciliação e consolidação integral

Fontes de escopo: pedido aprovado de H4, com H4.1, H4.2, H4.3 e os requisitos de telemetria e publicação. O pedido de continuação mantém esses critérios e explicita os 12 módulos. Os critérios de produto continuam na [H1 aprovada](../h1.md), inclusive E7 e os limites dos pilotos. A base de comparação desta rodada é a [H4 incremental](../h4.md), com as PRs #97 e #98. A H4 segue aberta ao aceite do proprietário.

| Requisito original | Entrega comprovada em #97/#98 | Lacuna no início da continuação |
| --- | --- | --- |
| H4.1 · uso independente por analista, UX e usuário simulado | Sessões distintas navegaram em aplicação real com PGN sintético. Há resultados para painel, importação local, biblioteca, análise da derrota, exercício, abertura, acervo e torneio. | Não houve um percurso completo de sincronização, treinador ao longo do plano, recuperação Woodpecker, finais com tablebase ou livros. Várias tentativas iniciais falharam por falta de rotas no instrumento. |
| H4.1 · diferentes forças, telas e necessidades de aprendizagem | Perfis simulados de 1000 a 1900, ensaios de 390 e 1440 px, posições iniciais e retorno à revisão. | Amostra de PGN curta e de força fixa. Sem revisão transversal de elementos visuais e representações enxadrísticas. |
| H4.1 · hierarquia, etapas, consistência, acessibilidade e descoberta | Revisão offscreen, transbordamento do perfil, JSON de erro, identidade opcional do PGN, acionamento de exercícios e exposição da SAN verificados. | Cobertura local. Filtros estreitos, instabilidade de retomada na última sessão, feedback do vínculo e escolha de perspectiva ainda em aberto. |
| H4.2 · priorizar e corrigir problemas funcionais/visuais | Tabelas compartilhadas, recuperação da biblioteca, mensagem textual da API, orientação da importação e ação direta, ocultação da SAN no estudo modelo. | Coerência dos tabuleiros, gráficos, formulários e feedback entre os módulos. A sessão pessoal podia escolher o lance do adversário antes de esclarecer a finalidade. |
| H4.2 · identidade, evidência real e contratos | Aparência existente preservada e mudanças verificadas com API real e fixtures isoladas. As 81 comparações passaram com a pilha. | Evidência de uso e falhas cross-module ainda parcial. |
| H4.2 · pedagogia aprovada | As duas classes de exercício já existem. Os incrementos facilitaram geração e estudaram o lance sem revelação antecipada. | T3 exige explicitar lado e objetivo. Correção do erro próprio e refutação do erro pelo adversário precisam ser discerníveis e selecionáveis no fluxo existente. Propostas P-A, P-B e P-C continuam limitadas aos pilotos. |
| H4.3 · jornadas completas em novas sessões | QA independente completou derrota, exercício, abertura e torneio, recuperou dados após reinício. UX independente navegou no celular. | Reteste de recuperação do exercício inconclusivo. Lacunas de jornada e acessibilidade nos módulos listados abaixo. |
| H4.3 · estados, telas e comparações antes/depois | Capturas e medidas de biblioteca/perfil, falha HTTP e geração a partir do vazio. Suite verde na #98. | Medir consistência global, verificar estados específicos dos módulos e repetir a regressão na revisão consolidada. |
| Telemetria, issues, contexto e PRs revisáveis | As duas PRs têm capturas, resultados, consumo, temas pendentes e vínculos de issues. | Registrar cobertura, achados, correções e limites da continuação antes de apresentar para aceite. |

## Inventário por módulo na base #98

| Módulo | Critério de referência | Evidência anterior | Prova a completar |
| --- | --- | --- | --- |
| Dashboard e diagnóstico de desempenho | M3–M4, T1, T5 | Corte de PGN curto e métricas de amostra H3 | Interpretar painel com amostra útil e vazia, relacionar diagnóstico e filtros |
| Importação e sincronização | A1–A4 | PGN e reassociação sem duplicação, bateria de transporte H3 | Conta sintética, sincronizar novamente, falha e indicação de estado |
| Biblioteca pessoal e revisão | B1–B2, R1–R2 | 390/1440 px, tecla Enter, análise e retomada, rotação | Fluxo integrado com motor, dados de origem e retorno |
| Análise computacional e livre | M1–M2, R1 | 7/7 avaliações, variante e erro de motor | Fila e variante com comparação de perspectiva e feedback |
| Treinador personalizado | T1–T2, T5 | Uma oportunidade e plano breve, amostra de uma derrota | Usar diagnóstico, iniciar/revisitar o plano e interpretar necessidade e limite |
| Exercícios pessoais | T3 | Dois tipos gerados, solução e retomada parcial | Escolher ambos os objetivos, provar lado e ausência de resposta antecipada |
| Woodpecker e repetição | T4 | Busca ou criação parcial, bateria de componentes | Coleção, interrupção/retomada, composição e indicação de vencimento |
| Aberturas e repertórios | R3 | Guardar Caro-Kann e buscar Najdorf | Recuperar a linha, treino no tabuleiro e distinção da fonte |
| Finais e tablebases | J12/E7 | Critério aprovado e testes isolados | Jogar final, interpretar resultado exato e ausência de base |
| Biblioteca histórica e partidas modelo | F1–F3, R3 | Candidatos e Smyslov–Stahlberg, SAN e recuperação do contexto | Navegar edição/posição e avaliar fluxo visual de estudo |
| Importação e estudo de livros | J10/E7 | Critério aprovado e testes de backend | Importar, revisar, conservar fonte, praticar/exportar e reencontrar |
| Perfil, torneios e calendário | C1–C4 | Perfil, evento local e persistência, C3 preservado | Conectar as superfícies, testar estados e limite de federação real |

## Avaliação da continuação

Quinze sessões iniciais em **b43a987** cruzaram cinco objetivos com três papéis independentes. O analista Sol avaliou adequação pedagógica, a UX Terra inspecionou a experiência móvel e o usuário Terra buscou objetivos sem roteiro de controles. O reteste da revisão **8820ab2** usou Sol para QA e Terra para UX e usuário em cinco sessões novas. Os perfis variaram de iniciante a competidor. Cada sessão usou a aplicação real com banco e navegador independentes. A sincronização usou servidor simulado, sem contas reais. As provas determinísticas foram reexecutadas no navegador. Duas sessões adicionais inspecionaram a retomada e a largura móvel na revisão 10c9d7c.

| Módulo avaliado | Ação e evidência | Decisão ou limite |
| --- | --- | --- |
| Painel e desempenho | Analista e usuário reuniram duas partidas. A vitória elegível entrou nos totais e a derrota curta permaneceu na biblioteca. Diagnóstico explicitou oportunidades e incerteza. | Total renomeado para o recorte, com regra de inclusão ao lado. Correção adicional de largura no painel preenchido a 390 px. Sem medida longitudinal. |
| Importação e sincronização | Três papéis experimentaram PGN e a conta fictícia. A repetição da consulta preservou duas partidas, com zero novos registros. | Resultado explica o sucesso sem novidades. Importação geral indica a entrada de materiais com fonte. Serviço externo simulado. |
| Biblioteca e revisão | QA reencontrou a derrota, leu a perspectiva de pretas e confirmou mate no fim. | Indicador terminal distingue mate de xeque e da ficha de resultado. Ajuste do indicador cortado a 390 px. Acesso por toque e teclado também verificado na #97. |
| Análise de motor e livre | UX e QA observaram fila e 7/7 avaliações. Na análise livre testaram 3…g6 e voltaram à linha principal. | O resultado segue a posição exibida. A avaliação de profundidade 9 apoia a defesa sem esgotar as alternativas. |
| Treinador | Analista e QA montaram plano com cobertura de uma única partida, identificaram pouco suporte para prioridade e iniciaram um exercício de defesa. | Iniciar e retomar junto do plano, links nos estados do currículo e finalidade das posições pessoais. O QA retomou a mesma sessão Defesa após recarregar. A prova automatizada confirma também o avanço à tentativa seguinte e o foco na ação de retomada. |
| Exercícios pessoais | QA resolveu 3…g6 de pretas antes do erro e 4.Dxf7# de brancas após 3…Nf6. Repetir a geração não criou itens novos. [Defesa](integral/defesa.png) · [Refutação](integral/refutacao.png) | Objetivo explícito, correção como padrão na origem pessoal, filtro preservado ao avançar. As outras origens continuam disponíveis. |
| Woodpecker e repetição | Usuário criou coleção, jogou 3…g6 e registrou dois ciclos de 1/1 sem dicas. O gate H3 também simula a espera de três dias e comprova vencimento. | Ciclos breves agora exibem segundos. Repetição imediata e agenda simulada não medem retenção humana. |
| Aberturas e repertórios | Os três papéis encontraram Caro-Kann e guardaram a linha para pretas. A suíte recupera a variante e o caminho até treino e partida modelo. | Na fixture de 1950 faltou uma partida da linha escolhida. A suíte usa PGN da Caro-Kann para verificar o recorte positivo. |
| Finais e tablebases | UX jogou Qd4+ e viu vitória preservada. E7 jogou Qd7, confirmou WDL 2 por Syzygy, reiniciou e recuperou o feedback. Sem base, viu resultado exato indisponível. [Com base](integral/final-exato.png) · [Sem base](integral/final-sem-base.png) | Feedback junto do tabuleiro e associado à posição atual. O ramo histórico da primeira configuração de final ficou vazio com o filtro da fixture. |
| Biblioteca histórica e modelos | As sessões navegaram em Kotov–Smyslov e Smyslov–Stahlberg, abriram a revisão e verificaram vez, metadados e revelação. A UX de desktop reviu posição e filtros. | Os valores dos filtros passaram a caber no celular e no desktop. Os recortes de Candidatos de 1950 e o retorno à edição continuam no gate. |
| Livros e estudo | Na primeira rodada faltaram descoberta e nomes acessíveis. No reteste, o usuário inseriu FEN e solução do autor, aprovou e resolveu Qxf7#. A prova E7 conserva fonte e exporta PGN com FEN idêntica. [Exercício resolvido](integral/livro.png) | Entrada contextual, rótulos e instrução de notação. A avaliação do usuário usou FEN e autoria fictícia. PDF, OCR e lotes têm regressão com fixtures. |
| Perfil, torneios e agenda | Usuário registrou interesse fictício. UX de desktop observou confirmação e lista atualizada. Teste de falha separa rejeição da escrita e falha de recarga depois de salvar. | A ação de recuperação refaz apenas a leitura. A homologação com federação e provedor verdadeiro continua fora das fixtures. [Confirmação](integral/agenda.png) |

### Medição transversal e decisões de interface

Foram medidas 15 superfícies em cada largura, incluindo as subáreas de revisão, partidas modelo e torneios. O recorte preenchido usa uma vitória longa sincronizada e uma derrota curta por PGN. A medida compara a largura do documento, os controles visíveis e os valores renderizados nos filtros. A observação independente complementa a medida, com tabuleiros, listas, gráficos, formulários, foco, mensagens de erro e comparação de hierarquia. Antes havia 46 px de excesso no painel preenchido a 390 px e cinco valores cortados em Partidas modelo. A 1440 px havia um valor cortado nessa tela. Depois, as 15 superfícies em cada largura ficaram sem excesso horizontal ou valores cortados na medição. [Medições comparativas](integral/medidas.json).

- Partidas modelo, 390 e 1440 px. [Antes no celular](integral/modelos-mobile-before.png) · [Depois no celular](integral/modelos-mobile-after.png) · [Depois no desktop](integral/modelos-desktop-after.png)
- Painel preenchido, 390 px. [Antes](integral/painel-mobile-before.png) · [Depois](integral/painel-mobile-after.png)
- Estado terminal na revisão, 390 px. [Antes](integral/mate-mobile-before.png) · [Depois](integral/mate-mobile-after.png)

#### Retomada e reprodução

O reteste de QA recuperou a sessão Defesa #1 e a mesma posição no mesmo perfil do navegador após recarregar. Na opção `restart` do instrumento, que cria um perfil de navegador novo e conserva o banco, montar novamente com os mesmos critérios recuperou o mesmo ID. Links explícitos para uma sessão e a persistência no mesmo perfil são cobertos pela regressão. A sessão nova que perdeu a dica visual ainda conserva a tentativa.

A comparação visual usa `node frontend/h4/layout.mjs DIRETORIO_DE_SAIDA`, após `python .harness/gate.py build` na revisão medida. O ensaio funcional usa `node frontend/h4/e7.mjs DIRETORIO_DE_SAIDA` com e sem `CHESSBUILDER_SYZYGY_DIR` apontando para as tabelas locais KQvK. O ensaio verifica fonte e FEN do livro, exportação, resolução, reabertura e posição do feedback de final ao navegar e retornar ao lance atual.

## Limites de interpretação

Sessões simuladas provam que a interface permite concluir as ações observadas. Retenção e transferência exigem coleta longitudinal com enxadristas. A interpretação de métricas continua condicionada à amostra. O [fechamento residual](pendencias.md) registra as verificações instrumentais de contraste. A homologação com leitores de tela reais fica na H5. A homologação federativa real pertence à sua trilha própria. O QA móvel ainda viu quebra de linha no rótulo do fuso e na indicação de mate. A informação permaneceu acessível. Avaliar a apresentação em dispositivos reais e a aprendizagem de longo prazo exige outra amostra. O aceite da H4 permanece com o proprietário.
