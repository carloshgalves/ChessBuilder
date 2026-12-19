# H4 · Consumo por sessão

Valores reconciliados com os registros locais das sessões e a saída do CLI. O último campo de entrada inclui o contexto acumulado da sessão. A recuperação por compactação tem contagem observável. O CLI não isola tokens recuperados como rubrica de cobrança.

| Tarefa | Persona | Modelo efetivo | Tentativa | Cache | Entrada sem cache | Saída | Compactações | Entrada inicial → final | Retrabalho |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| H4.1 · Uso do treinamento | Analista | Sol 6.2 · medium | 1 | 1.050.909 | 55.909 | 2.948 | 0 | 13.475 → 65.044 | Rotas de tempo e repetição requerem nova prova |
| H4.1 · Preparação móvel | UX | Terra 6.1 · medium | 1 | 616.967 | 27.640 | 2.465 | 0 | 12.141 → 35.498 | Rotas de preparação requerem nova prova |
| H4.1 · Derrota até o treino | Usuário simulado | Terra 6.1 · medium | 1 | 946.930 | 37.409 | 2.633 | 0 | 12.025 → 45.243 | Rotas de repetição e torneio requerem nova prova |
| H4.2 · Biblioteca, perfil e erros | Desenvolvedor | Sol 6.2 · medium | 1 | 1.624.208 | 65.238 | 13.020 | 0 | 14.705 → 74.730 | As provas de navegador foram executadas fora da sessão após a recusa do sandbox |
| H4.3 · Jornada com reabertura | QA | Sol 6.2 · medium | 1 | 728.963 | 54.799 | 1.908 | 0 | 13.425 → 63.949 | Nenhum |
| H4.3 · Preparação móvel | UX | Terra 6.1 · medium | 2 | 1.054.763 | 34.533 | 2.581 | 0 | 12.191 → 45.183 | Nova sessão após ampliar o instrumento |
| H4.3 · Derrota até o treino | Usuário simulado | Terra 6.1 · medium | 2 | 647.975 | 26.395 | 2.187 | 0 | 12.029 → 37.066 | Nova sessão após ampliar o instrumento |
| H4 · Rótulos das capturas | Desenvolvedor | Luna 6 · low | 1 | 0 | 12.299 | 18 | 0 | 12.299 → 12.299 | Resposta recusada pelo esquema |
| H4 · Rótulos das capturas | Desenvolvedor | Luna 6 · low | 2 | 10.112 | 2.185 | 33 | 0 | 12.297 → 12.297 | O pacote pede o campo result explicitamente |
