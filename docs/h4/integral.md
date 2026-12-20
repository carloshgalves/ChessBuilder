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
