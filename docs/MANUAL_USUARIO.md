# Manual do usuário

## 1. Iniciar o sistema

Na primeira execução com Docker, gere o arquivo de configuração:

```bash
python scripts/prepare_env.py
```

Depois, inicie os serviços:

```bash
docker compose up -d --build
```

Abra `http://localhost:8000`. O usuário inicial normalmente é `admin`; a senha é exibida pelo gerador e armazenada em `.env` como `ADMIN_PASSWORD`.

Altere a senha em **Minha conta > Alterar senha** antes de cadastrar dados reais.

Para acompanhar a inicialização:

```bash
docker compose logs -f app
```

## 2. Ordem recomendada de configuração

1. Revise os usuários e perfis de acesso.
2. Cadastre ou importe os funcionários.
3. Confira a regra de horas extras vigente.
4. Cadastre o calendário DSR de cada competência.
5. Confira as versões e faixas de INSS, IRRF e redução do IRRF.
6. Confira a dedução por dependente e o desconto simplificado.
7. Lance e calcule as folhas.
8. Revise a memória de cálculo e feche as folhas aprovadas.
9. Exporte o relatório consolidado e faça backup do banco.

## 3. Funcionários

Em **Funcionários**, use **Novo funcionário** para informar matrícula, nome, salário-base, jornada mensal, dependentes e descontos-padrão. O salário pode permanecer zero enquanto o cadastro estiver incompleto, mas a folha não será calculada até que ele seja maior que zero.

Uma folha calculada guarda cópias dos dados usados. Alterar o cadastro do funcionário não modifica automaticamente valores antigos. Folhas em rascunho podem ser recalculadas; folhas fechadas precisam ser reabertas por um administrador.

## 4. Calendário DSR

Cadastre uma linha por competência, informando dias úteis e domingos/feriados. O DSR é calculado separadamente para HE comum, sábado e domingo.

O calendário usado por uma folha fechada fica bloqueado. Para corrigir uma competência fechada, um administrador deve reabrir a folha, ajustar o calendário e recalcular.

## 5. Regras de horas extras

Cada regra possui vigência e pode ser ativada ou inativada. Os percentuais são informados como adicionais, por exemplo `60` para adicional de 60%, sem somar os 100% da hora normal.

A regra inicial distribui as horas comuns em três faixas: primeiras 20 horas, 20 horas seguintes e excedente. Sábado e domingo possuem percentuais próprios.

Versões usadas por folhas fechadas são imutáveis. Cadastre uma nova versão para mudanças futuras.

## 6. Tabelas fiscais

Cada tipo de tabela possui duas camadas:

- **Versão:** nome, vigência, fonte, observações e estado ativo.
- **Faixas:** limites, alíquota e parâmetros específicos do cálculo.

A folha seleciona automaticamente a versão aplicável. INSS usa a competência; IRRF, redução e parâmetros usam a data de pagamento.

O motor valida a continuidade das faixas antes de calcular. Cadastros incompletos ou inconsistentes geram uma mensagem e impedem o fechamento.

## 7. Lançamento da folha

Em **Folhas > Nova folha**, informe funcionário, competência, data de pagamento, horas e minutos por categoria, descontos opcionais, outros descontos e adiantamento.

Campos de substituição de transporte, cesta básica e plano de saúde podem ficar vazios para usar os valores-padrão do funcionário. Preencher `0` substitui explicitamente o desconto por zero.

Ao salvar, a aplicação calcula:

- valor da hora;
- HE por faixa e categoria;
- DSR por categoria;
- total de HE com DSR;
- remuneração bruta;
- INSS progressivo;
- dedução mais vantajosa do IRRF;
- IRRF bruto, redução e desconto final;
- líquido antes do adiantamento e pagamento.

## 8. Fechamento e reabertura

**Fechar folha** recalcula uma última vez e congela o registro. Repetir o fechamento não recalcula nem altera os valores.

Somente administradores podem reabrir uma folha. A reabertura permite editar e recalcular, portanto deve ser usada com controle. As ações entram na auditoria.

## 9. Relatórios e API

A lista de folhas permite exportar os registros filtrados. Também existem:

- relatório consolidado em `/relatorios/folha.xlsx`;
- espelho individual no detalhe da folha;
- consulta JSON em `/api/payrolls/{id}`;
- documentação da API em `/docs`, após autenticação;
- healthcheck em `/api/health`.

## 10. Importação da planilha

Antes de importar, faça backup. Valide primeiro sem gravar:

```bash
python scripts/importar_planilha.py "/caminho/arquivo.xlsx" --simular
```

Para efetivar e atualizar folhas ainda abertas:

```bash
python scripts/importar_planilha.py "/caminho/arquivo.xlsx" --substituir-rascunhos
```

No Docker:

```bash
docker compose cp arquivo.xlsx app:/tmp/arquivo.xlsx
docker compose exec app python scripts/importar_planilha.py /tmp/arquivo.xlsx --simular
docker compose exec app python scripts/importar_planilha.py /tmp/arquivo.xlsx --substituir-rascunhos
```

Linhas inválidas são relatadas e não deixam folhas parcialmente gravadas.

## 11. Backup e restauração

Criar backup do PostgreSQL:

```bash
python scripts/docker_db.py backup
```

Restaurar:

```bash
python scripts/docker_db.py restore backups/nome_do_arquivo.backup
```

A restauração interrompe a aplicação temporariamente e substitui o conteúdo do banco. Teste o procedimento em ambiente separado antes de usá-lo sobre a base principal.

No modo SQLite local, com a aplicação parada:

```bash
python scripts/backup_banco.py
```

## 12. Perfis

- **Administrador:** acesso total, usuários, exclusões, reabertura e auditoria.
- **Operador:** cadastros, lançamentos, cálculos e fechamento.
- **Consulta:** visualização, relatórios e API autenticada.

O sistema impede que o último administrador ativo seja rebaixado, inativado ou excluído.

## 13. Encerrar e atualizar

Encerrar sem remover o banco:

```bash
docker compose down
```

Após atualizar o código:

```bash
docker compose up -d --build
```

O entrypoint aplica as migrações pendentes antes de iniciar o servidor. Não use `docker compose down -v` salvo quando a intenção for apagar definitivamente o volume do PostgreSQL.
