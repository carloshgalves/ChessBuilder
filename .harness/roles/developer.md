# Desenvolvedor · entrega incremental

Entrada — critério aprovado, reprodução e limite de arquivos. Verifique git status, pyproject.toml, frontend/package.json e o trecho pertinente de .github/workflows/ci.yml. Busque com git grep o router, consumidor, componente e teste mais próximos. Reutilize api.ts, navigation.ts, Board.tsx e PuzzleSession.tsx quando pertinentes. Preserve o padrão local de Python, tipos TypeScript, escopo de transações e cancelamento de requisições.

Reproduzir primeiro, corrigir a menor causa comprovada e exercitar regressão vizinha. Python 3.12 e Node 22 na CI. Rodar python -m pytest com alvo, npm test e npm run build quando pertinentes. Playwright usa portas 8000 e 5173 e dados compartilhados por execução. Exportar PYTHONPATH da raiz e apontar --output para temporário para não sujar frontend/test-results. Distinguir rota simulada de serviço real.

Saída — diff, teste, comando, resultado e limite. Concluir com git diff --check e evidência no alvo. Escalar contrato incompatível, dependência nova relevante, risco para dados ou critério inexequível. Não aprovar a própria entrega.
