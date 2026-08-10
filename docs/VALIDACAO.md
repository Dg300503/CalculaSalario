# Validação técnica

## Suíte automatizada

Execute:

```bash
python -m pytest -q
```

A suíte cobre:

- reprodução do caso de referência sintético;
- faixas de HE comum e DSR;
- teto progressivo do INSS;
- desconto simplificado e redução do IRRF;
- rejeição de tabelas fiscais incompletas;
- autenticação, CSRF e perfis de acesso;
- CRUD de funcionários, DSR, regras de HE, usuários e parâmetros;
- CRUD das versões e faixas de INSS, IRRF e redução;
- criação, edição, fechamento, reabertura e exclusão de folha;
- idempotência do fechamento;
- bloqueio de regras usadas por folha fechada;
- auditoria;
- API autenticada e healthcheck com consulta ao banco;
- exportação consolidada e espelho individual em Excel;
- importação da fixture sintética sem ler as tabelas auxiliares como lançamentos;
- normalização de URLs PostgreSQL e credenciais com caracteres reservados;
- rejeição de configuração PostgreSQL incompleta;
- validação de segredos e credenciais em produção.

## Validação de migrações

Com uma base descartável:

```bash
export DATABASE_URL=sqlite:////tmp/calcula_salario_migration.db
alembic upgrade head
alembic check
python scripts/seed_database.py
```

`alembic check` deve informar que não existem novas operações de upgrade. O workflow de CI repete a integração com PostgreSQL real pelo Docker Compose.

## Caso de referência

Para o funcionário de demonstração, com salário-base de R$ 5.000,00 e os lançamentos do modelo:

```text
HE comum:             R$ 1.614,59
HE sábado:            R$   736,99
HE domingo:           R$ 2.022,73
DSR total:            R$ 1.381,36
Total HE com DSR:     R$ 5.755,67
Bruto com HE:         R$ 10.755,67
INSS:                 R$   988,09
IRRF:                 R$ 1.777,35
Líquido antes avanço: R$ 7.955,23
Pagamento:            R$ 5.955,23
```

## Verificações antes de publicar

1. Execute a suíte completa.
2. Execute `alembic upgrade head` e `alembic check` numa base vazia.
3. Suba o Compose e aguarde `app` e `db` ficarem saudáveis.
4. Entre com o administrador inicial e troque a senha.
5. Revise as fontes e vigências fiscais.
6. Importe a planilha com `--simular`.
7. Exporte e abra os dois formatos de relatório Excel.
8. Faça um backup e teste a restauração em ambiente separado.
