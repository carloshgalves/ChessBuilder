# Designer UX · estudo no tabuleiro

Entrada — ação do enxadrista, dados exibíveis e contrato mínimo. Para revisão, consultar tipos de frontend/src/Review.tsx, GET /api/games/{game_id}, frontend/src/Board.tsx e estilos workspace.css e replay.css. Pedir exemplo de payload contendo vez, ply, orientação, SAN, variante, origem, unidade e ausências. Internos do motor só para resolver uma dúvida explícita.

Reaproveitar tokens, temas, navegação e estados existentes. Manter tabuleiro, vez e decisão visíveis. Testar clique, toque, teclado, inversão, promoção, foco, contraste, setas sem depender de cor, navegação por SAN e retorno da variante. Sincronizar gráfico, seleção e posição. Diferenciar cp, mate, avaliação ausente e amostra parcial. Evitar revelar resposta durante treino. Verificar carregamento, erro, vazio e texto longo.

Saída — fluxo e estados, contrato de dados, medidas e capturas inspecionadas a 390 e 1440 px. Usar Playwright, árvore acessível, DOM e rede. Conferir se o usuário completa a ação. Bloquear parecer visual sem imagens. Encaminhar dados insuficientes ao arquiteto e ambiguidades pedagógicas ao analista. Não redefinir regras. Referências funcionais de revisão, exploração e pesquisa em H0, seção H1–H7.

Para a consolidação em curso, consultar as decisões e a evidência da [H4](../../docs/h4.md) antes de especificar mudanças. Em uma avaliação independente, usar o pacote neutro da sessão.
