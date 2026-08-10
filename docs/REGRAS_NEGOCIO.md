# Regras de negócio da folha

## 1. Referências temporais

Cada cadastro variável possui vigência inicial, vigência final opcional e indicador de atividade.

- A regra de horas extras é selecionada pela competência.
- O calendário DSR é selecionado pela competência exata.
- A tabela do INSS é selecionada pela competência.
- A tabela do IRRF, a redução do IRRF e os parâmetros de dedução são selecionados pela data de pagamento.
- Havendo mais de um registro aplicável, prevalece o registro ativo com início de vigência mais recente.

Uma folha fechada bloqueia a alteração ou exclusão das versões utilizadas. Atualizações devem ser cadastradas em uma nova versão.

## 2. Entradas da folha

- Funcionário.
- Competência.
- Data de pagamento.
- Horas e minutos comuns.
- Horas e minutos de sábado.
- Horas e minutos de domingo.
- Substituições opcionais dos descontos de transporte, cesta básica e plano de saúde.
- Outros descontos.
- Adiantamento.

Cada funcionário possui salário bruto, jornada mensal, dependentes, outras deduções legais do IRRF e descontos-padrão.

## 3. Conversão de horas

Para cada categoria:

```text
horas_decimais = horas_informadas + minutos / 60
```

Os minutos devem estar entre 0 e 59. Horas e valores de desconto não podem ser negativos.

## 4. Valor da hora

```text
valor_hora = salario_bruto / jornada_mensal
```

O salário deve ser maior que zero no momento do cálculo. A jornada mensal também deve ser maior que zero.

## 5. Horas extras comuns

Pela regra inicial de 2026:

```text
horas_60 = menor(horas_comuns, 20)
horas_65 = menor(maior(horas_comuns - 20, 0), 20)
horas_85 = maior(horas_comuns - 40, 0)
```

Valores:

```text
HE_60 = horas_60 * valor_hora * 1,60
HE_65 = horas_65 * valor_hora * 1,65
HE_85 = horas_85 * valor_hora * 1,85
HE_comum = HE_60 + HE_65 + HE_85
```

Os limites e adicionais são parametrizados no cadastro da regra de horas extras.

## 6. Sábado e domingo

Pela regra inicial:

```text
HE_sabado = horas_sabado * valor_hora * 1,75
HE_domingo = horas_domingo * valor_hora * 2,00
```

Os adicionais de 75% e 100% são cadastráveis.

## 7. DSR sobre horas extras

O DSR é calculado por categoria:

```text
DSR_comum = HE_comum / dias_uteis * domingos_feriados
DSR_sabado = HE_sabado / dias_uteis * domingos_feriados
DSR_domingo = HE_domingo / dias_uteis * domingos_feriados
```

Quando os dias úteis forem zero, o DSR será zero para evitar divisão inválida. O calendário deve ser conferido antes do fechamento.

```text
total_DSR = DSR_comum + DSR_sabado + DSR_domingo
total_HE = HE_comum + HE_sabado + HE_domingo + total_DSR
salario_bruto_com_HE = salario_bruto + total_HE
```

## 8. INSS progressivo

O cálculo percorre as faixas em ordem. Em cada faixa, aplica-se a alíquota apenas à parcela da base contida nela.

Pseudocódigo:

```text
contribuicao = acumulado_das_faixas_anteriores
contribuicao += (base - limite_anterior) * aliquota_da_faixa_atual
```

Quando a base ultrapassa o teto da última faixa, utiliza-se a contribuição máxima cadastrada para essa faixa.

Antes do cálculo, o sistema valida se as faixas começam em zero, são contínuas, possuem alíquotas não negativas e se a contribuição acumulada no teto de cada faixa confere com o cálculo progressivo. Uma tabela inconsistente bloqueia o cálculo em vez de produzir um desconto silenciosamente incorreto.

Tabela inicial de 2026:

| Faixa | De | Até | Alíquota | Contribuição acumulada máxima |
| ---: | ---: | ---: | ---: | ---: |
| 1 | R$ 0,00 | R$ 1.621,00 | 7,50% | R$ 121,58 |
| 2 | R$ 1.621,01 | R$ 2.902,84 | 9,00% | R$ 236,94 |
| 3 | R$ 2.902,85 | R$ 4.354,27 | 12,00% | R$ 411,11 |
| 4 | R$ 4.354,28 | R$ 8.475,55 | 14,00% | R$ 988,09 |

Fonte: https://www.gov.br/inss/pt-br/direitos-e-deveres/inscricao-e-contribuicao/tabela-de-contribuicao-mensal

## 9. Base e deduções do IRRF

```text
deducoes_legais = INSS
                  + dependentes * deducao_por_dependente
                  + outras_deducoes_legais

deducao_utilizada = maior(deducoes_legais, desconto_simplificado_mensal)
base_IRRF = maior(salario_bruto_com_HE - deducao_utilizada, 0)
```

Parâmetros iniciais de 2026:

- Dedução por dependente: R$ 189,59.
- Desconto simplificado mensal: R$ 607,20.

## 10. Faixas do IRRF

```text
IRRF_bruto = maior(base_IRRF * aliquota - parcela_a_deduzir, 0)
```

As faixas devem começar em zero, ser contínuas e terminar com uma faixa sem limite máximo. A tabela de redução também deve começar em zero e usar, em cada faixa, exclusivamente um limite fixo ou uma fórmula completa com constante e fator.

Tabela mensal inicial de 2026:

| De | Até | Alíquota | Parcela a deduzir |
| ---: | ---: | ---: | ---: |
| R$ 0,00 | R$ 2.428,80 | 0,00% | R$ 0,00 |
| R$ 2.428,81 | R$ 2.826,65 | 7,50% | R$ 182,16 |
| R$ 2.826,66 | R$ 3.751,05 | 15,00% | R$ 394,16 |
| R$ 3.751,06 | R$ 4.664,68 | 22,50% | R$ 675,49 |
| R$ 4.664,69 | sem limite | 27,50% | R$ 908,73 |

Fonte: https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026

## 11. Redução mensal do IRRF de 2026

A redução usa o rendimento tributável mensal antes das deduções, representado no sistema pelo salário bruto com horas extras.

```text
até R$ 5.000,00:
    reducao = menor(IRRF_bruto, R$ 312,89)

de R$ 5.000,01 a R$ 7.350,00:
    reducao_calculada = maior(978,62 - 0,133145 * rendimento, 0)
    reducao = menor(IRRF_bruto, reducao_calculada)

acima de R$ 7.350,00:
    reducao = 0
```

```text
IRRF = maior(IRRF_bruto - reducao, 0)
```

Fonte: https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm

## 12. Líquidos e pagamento

```text
salario_apos_INSS = salario_bruto_com_HE - INSS

salario_com_descontos = salario_bruto_com_HE
                         - transporte
                         - IRRF
                         - INSS
                         - cesta_basica
                         - plano_saude
                         - outros_descontos

pagamento = salario_com_descontos - adiantamento
```

## 13. Arredondamento

- Valores monetários são arredondados para duas casas decimais pelo método `ROUND_HALF_UP` em cada etapa prevista no modelo.
- O valor da hora e a redução intermediária do IRRF mantêm seis casas decimais antes do arredondamento final.
- Horas totais são mantidas com três casas decimais.

## 14. Fechamento e histórico

Ao calcular, a folha grava:

- valores atuais do funcionário em campos de snapshot;
- identificadores das versões das tabelas e regras usadas;
- resultados de cada etapa;
- data do cálculo e versão do motor;
- representação JSON dos vínculos e resultados.

Ao fechar a folha:

- os dados deixam de ser editáveis;
- o recálculo normal é bloqueado;
- versões utilizadas ficam protegidas contra alteração e exclusão;
- somente administrador pode reabrir a folha.
