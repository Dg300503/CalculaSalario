# Arquitetura do sistema

## Visão geral

A aplicação usa uma arquitetura web monolítica, adequada para implantação local, rede interna ou contêiner. A interface e a API compartilham o mesmo motor de regras e o mesmo banco de dados, evitando duplicação de cálculo.

```text
Navegador
   |
   | HTTP/HTTPS + sessão
   v
FastAPI / Uvicorn
   |-- Rotas HTML/Jinja2
   |-- API JSON/OpenAPI
   |-- Exportação Excel
   |-- Autenticação, CSRF e perfis
   v
Camada de regras de negócio
   v
SQLAlchemy 2
   |
   +-- PostgreSQL no Docker Compose
   +-- SQLite no modo local simples

Alembic -> histórico e atualização do esquema
```

## Componentes

### `app/main.py`

- Cria a aplicação FastAPI.
- Mantém a inicialização automática do SQLite para o modo local.
- No Docker, recebe o banco já migrado e semeado pelo entrypoint.
- Registra middleware de autenticação e sessão.
- Monta os arquivos estáticos e os roteadores.
- Padroniza páginas de erro e erros da API.

### `app/database.py`

- Normaliza `DATABASE_URL` para Psycopg 3.
- Monta URLs PostgreSQL por componentes `DB_*`, preservando caracteres especiais nas credenciais.
- Configura pool, timeout, reciclagem e `pool_pre_ping`.
- Habilita chaves estrangeiras no SQLite.
- Expõe a verificação de conectividade usada pelo healthcheck.

### `docker/entrypoint.sh`

- Valida variáveis e credenciais obrigatórias.
- Aguarda o banco responder.
- Aplica `alembic upgrade head`.
- Executa o seed idempotente uma única vez.
- Inicia o Uvicorn com a quantidade configurada de workers.

### `scripts/prepare_env.py` e `scripts/check_config.py`

- Geram um `.env` local com segredos aleatórios.
- Rejeitam valores de exemplo e credenciais curtas em produção.
- Não registram os segredos nos logs de inicialização.

### `migrations/`

Contém o ambiente Alembic e as revisões versionadas do esquema. Mudanças estruturais futuras devem ser entregues como novas revisões, sem editar migrações já aplicadas em produção.

### `app/models.py`

Define as entidades:

- `User`.
- `Employee`.
- `DsrCalendar`.
- `OvertimeRule`.
- `InssTable` e `InssBracket`.
- `IrrfTable` e `IrrfBracket`.
- `IrrfReductionTable` e `IrrfReductionBracket`.
- `TaxParameterSet`.
- `Payroll`.
- `AuditLog`.

### `app/calculations.py`

Contém funções puras e o orquestrador de cálculo:

- conversão de horas e minutos;
- distribuição das horas comuns entre as faixas;
- cálculo de HE e DSR;
- INSS progressivo;
- faixa, dedução e redução do IRRF;
- descontos e pagamento;
- seleção de cadastros vigentes;
- snapshots e metadados da execução.

### `app/locks.py`

Protege tabelas, regras e calendários usados por folhas fechadas. O objetivo é impedir alterações retroativas e manter rastreabilidade.

### `app/routes/`

| Módulo | Responsabilidade |
| --- | --- |
| `auth.py` | Login e logout. |
| `dashboard.py` | Indicadores e avisos operacionais. |
| `employees.py` | CRUD de funcionários. |
| `dsr.py` | CRUD do calendário DSR. |
| `overtime.py` | CRUD das regras de HE. |
| `tax.py` | CRUD das versões e faixas de INSS, IRRF e redução. |
| `parameters.py` | CRUD dos parâmetros de IRRF. |
| `payrolls.py` | CRUD, cálculo, fechamento e exportação da folha. |
| `users.py` | CRUD de usuários, alteração de senha e auditoria. |
| `reports.py` | Exportações consolidadas e espelho individual. |
| `api.py` | Saúde da aplicação e consulta JSON. |

### `app/security.py`

- Senhas PBKDF2-SHA256 com salt aleatório e 390.000 iterações.
- Comparação em tempo constante.
- Token CSRF para operações de escrita.
- Controle de acesso por papel.
- Mensagens temporárias de interface.

### `app/exports.py`

Gera arquivos Excel consolidados e espelhos individuais, com formatos monetários, datas, percentuais e referências das tabelas usadas.

### `scripts/import_workbook.py`

Lê a planilha de origem com OpenPyXL e converte cadastros e lançamentos para o modelo relacional. Cada folha é recalculada pelo motor do sistema. A importação usa transação aninhada por linha para não persistir registros parcialmente inválidos.

## Modelo de dados simplificado

```text
Employee 1 ----- N Payroll N ----- 1 DsrCalendar
                         |
                         +--------- 1 OvertimeRule
                         +--------- 1 InssTable 1 ----- N InssBracket
                         +--------- 1 IrrfTable 1 ----- N IrrfBracket
                         +--------- 0..1 IrrfReductionTable 1 ----- N IrrfReductionBracket
                         +--------- 1 TaxParameterSet

User 1 ----- N AuditLog
```

## Fluxo de cálculo

1. Normaliza a competência para o primeiro dia do mês.
2. Carrega o funcionário.
3. Seleciona a regra de HE e a tabela INSS vigentes na competência.
4. Carrega o calendário DSR da competência exata.
5. Seleciona IRRF, redução e parâmetros vigentes na data de pagamento.
6. Valida salário, jornada, horas, minutos e descontos.
7. Calcula hora-base, HE, DSR, total de HE e remuneração bruta.
8. Calcula INSS progressivo.
9. Calcula deduções, base, faixa e redução do IRRF.
10. Calcula valores líquidos e pagamento.
11. Grava snapshots, vínculos, versão e detalhamento JSON.

## Integridade e concorrência

- Chaves estrangeiras são habilitadas explicitamente no SQLite.
- Existe uma única folha por funcionário e competência.
- Datas iniciais de vigência são únicas em cada tipo de tabela.
- Posições das faixas são únicas dentro de cada versão.
- Exclusões com vínculos são bloqueadas pelas restrições do banco e pelas regras da aplicação.
- Operações de escrita utilizam transações SQLAlchemy.

O Compose usa PostgreSQL para permitir concorrência entre usuários e evolução controlada do esquema. O SQLite permanece disponível para execução local simples, testes e cenários de usuário único. O pool SQLAlchemy deve ser dimensionado junto com `WEB_CONCURRENCY`, pois cada worker mantém seu próprio pool.

## Segurança de implantação

Para produção:

1. Defina uma `SECRET_KEY` longa e aleatória.
2. Troque a senha inicial do administrador.
3. Use HTTPS e `HTTPS_ONLY=true`.
4. Restrinja o acesso à aplicação por rede e firewall.
5. Proteja o volume do PostgreSQL e as cópias de segurança.
6. Restrinja a rede e as credenciais do banco.
7. Configure logs, monitoramento, atualização de dependências e política de retenção.
8. Teste periodicamente a restauração dos backups.
9. Valide permissões e tabelas legais antes de cada fechamento.

## Evoluções possíveis

- Cálculo em lote por competência.
- Férias, 13º, rescisões e FGTS.
- Rubricas configuráveis.
- Integração com ponto eletrônico.
- Eventos eSocial.
- Assinatura/imutabilidade criptográfica dos fechamentos.
- Relatórios contábeis e centros de custo.
- API com autenticação por token para integrações.
