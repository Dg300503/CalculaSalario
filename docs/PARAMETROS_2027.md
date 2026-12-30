# Virada da folha para 2027

Em 30/12/2026, o [Decreto 13.219/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13219.htm) fixa o mínimo de janeiro em R$ 1.743,00. O verificador usa esse valor somente para conferência. A tabela completa do INSS ainda depende de confirmação na portaria oficial.

## Conferência em homologação

Na raiz do projeto, com o banco configurado e migrado, execute `python -m scripts.verificar_2027`. O comando lê os cadastros sem gravar. Retorna 1 se houver pontos para revisão e 0 se não detectar alertas. A amostra usa o primeiro dia de cada mês para competência e pagamento. Para pagamentos em outra data, use a função conferir com a competência normalizada no dia 1 e a data real de pagamento.

## Cadastro e aprovação

1. O responsável pela folha deve conferir as faixas, alíquotas, teto e contribuições acumuladas do INSS na portaria de 2027. Cadastre nova versão desde 01/01/2027 com a fonte. Não copie os limites de 2026 nem atualize somente a primeira faixa.
2. Confira na [Receita Federal](https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas) a tabela mensal, redução, dependentes e desconto simplificado pela data do pagamento. Crie versões nas datas de mudança. Documente as regras que continuam válidas mesmo com alerta de ano anterior.
3. Valide horas extras pela convenção aplicável e confira os 12 meses abaixo.
4. Simule dezembro pago em janeiro e a folha de janeiro. Confira limites e um centavo acima de cada faixa, teto e reduções. Compare com cálculo independente e valide os snapshots de folhas fechadas antes de liberar.

O seed tributário permanece intacto. O diagnóstico não bloqueia cálculos nem certifica conformidade fiscal.

## DSR de Contagem (MG)

Na primeira execução do seed atualizado, os meses ausentes de 2027 são incluídos em bases novas e existentes. Valores anteriores são preservados. Confira divergências com o verificador antes do fechamento.

O calendário Centrasa/FIEMG considera segunda a sábado, exceto feriados. Inclui 19/03, 26/03 e 27/05 em Contagem. Carnaval e datas exclusivas de Betim e Belo Horizonte não acrescentam descansos.

| Mês | Úteis | Domingos e feriados | Dias de feriado |
|---|---:|---:|---|
| 1 | 25 | 6 | 1 |
| 2 | 24 | 4 | — |
| 3 | 25 | 6 | 19, 26 |
| 4 | 25 | 5 | 21 |
| 5 | 24 | 7 | 1, 27 |
| 6 | 26 | 4 | — |
| 7 | 27 | 4 | — |
| 8 | 26 | 5 | — |
| 9 | 25 | 5 | 7 |
| 10 | 25 | 6 | 12 |
| 11 | 23 | 7 | 2, 15, 20 |
| 12 | 26 | 5 | 25 |
| Total | 301 | 64 | 12 feriados |
