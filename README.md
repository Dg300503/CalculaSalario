# CalculaSalario

Sistema web de folha de pagamentos para controlar funcionários, horas extras, DSR, INSS, IRRF, descontos, adiantamentos e pagamento líquido, com histórico das regras usadas em cada fechamento.

## Stack

- Python 3.12
- FastAPI + Uvicorn
- SQLAlchemy 2
- PostgreSQL 17 no Docker Compose
- SQLite para desenvolvimento local simples
- Alembic para migrations
- Jinja2 + HTML5 + CSS3 + JavaScript
- OpenPyXL para importação e exportação Excel
- Pytest + HTTPX para testes
- GitHub Actions para CI

## Funcionalidades

- CRUD de funcionários, salário, jornada, dependentes e descontos padrão.
- CRUD do calendário DSR por competência.
- CRUD de regras versionadas de horas extras.
- CRUD de versões e faixas de INSS.
- CRUD de versões e faixas de IRRF.
- CRUD das faixas de redução mensal do IRRF.
- CRUD dos parâmetros de dedução por dependente e desconto simplificado.
- CRUD de usuários com perfis administrador, operador e consulta.
- Criação, edição, recálculo, fechamento, reabertura e exclusão de folhas.
- Snapshots para preservar valores históricos de folhas fechadas.
- Auditoria das operações.
- Exportação consolidada e espelho individual em Excel.
- Importação da planilha original.
- API JSON autenticada e endpoint público de healthcheck.

## Regras principais

O motor calcula valor da hora, HE comum por faixas de 60%, 65% e 85%, HE de sábado e domingo, DSR por categoria, INSS progressivo, IRRF com comparação entre deduções legais e desconto simplificado, redução mensal do IRRF, demais descontos, adiantamento e pagamento líquido.

As regras e tabelas são versionadas por vigência. Folhas fechadas registram os identificadores usados e ficam protegidas contra recálculo acidental. Alterações futuras devem ser feitas por novas versões, preservando o histórico.

## Docker + PostgreSQL

### 1. Clone

```bash
git clone https://github.com/Dg300503/CalculaSalario.git
cd CalculaSalario
```

### 2. Gere o `.env`

```bash
python scripts/prepare_env.py
```

O `.env` recebe uma `SECRET_KEY`, senha administrativa e senha PostgreSQL aleatórias. O arquivo não é versionado.

### 3. Inicie

```bash
docker compose up -d --build
```

### 4. Verifique

```bash
docker compose ps
docker compose logs -f app db
curl http://localhost:8000/api/health
```

A aplicação fica disponível em `http://localhost:8000`.

No primeiro acesso, use o usuário `admin` e a senha exibida por `scripts/prepare_env.py`. Troque a senha após entrar.

## Arquitetura Docker

```text
Navegador
   |
   v
+---------------------------+
| app                       |
| FastAPI + Uvicorn         |
| SQLAlchemy + Psycopg 3    |
+-------------+-------------+
              |
              v
+---------------------------+
| db                        |
| PostgreSQL 17             |
| volume postgres_data      |
+---------------------------+
```

O PostgreSQL fica somente na rede interna do Compose e seus dados persistem no volume `postgres_data`.

O entrypoint da aplicação:

1. valida a configuração;
2. aguarda o PostgreSQL;
3. aplica `alembic upgrade head`;
4. executa o seed idempotente;
5. inicia o Uvicorn.

## Execução local sem Docker

```bash
python -m venv .venv
```

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python scripts/prepare_env.py
python -m app
```

Linux/macOS:

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/prepare_env.py
python -m app
```

Sem `DATABASE_URL` ou `DB_HOST`, o modo local usa SQLite em `data/folha.db`.

## Testes

```bash
python -m pytest -q
```

A suíte cobre cálculos, CRUDs, permissões, fechamento e reabertura, auditoria, healthcheck, exportação, importação e configuração do PostgreSQL.

## Migrations

Aplicar todas as migrations:

```bash
alembic upgrade head
```

Conferir a revisão:

```bash
alembic current
```

Validar se os modelos exigem nova migration:

```bash
alembic check
```

Nunca edite uma migration já aplicada em produção. Crie uma nova revisão para mudanças de schema.

## Backup PostgreSQL

```bash
python scripts/docker_db.py backup
```

Restauração:

```bash
python scripts/docker_db.py restore backups/ARQUIVO.backup
```

A restauração substitui o conteúdo atual do banco e deve ser testada antes em ambiente separado.

## Importação Excel

Validar sem gravar:

```bash
python scripts/importar_planilha.py "/caminho/arquivo.xlsx" --simular
```

Importar e substituir folhas ainda em rascunho:

```bash
python scripts/importar_planilha.py "/caminho/arquivo.xlsx" --substituir-rascunhos
```

## Estrutura

```text
CalculaSalario/
├── .github/workflows/ci.yml
├── app/
│   ├── routes/
│   ├── static/
│   ├── templates/
│   ├── calculations.py
│   ├── database.py
│   ├── exports.py
│   ├── models.py
│   └── main.py
├── docker/entrypoint.sh
├── docs/
├── migrations/
├── scripts/
├── tests/
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
└── requirements.txt
```

## Documentação

- `docs/ARQUITETURA.md`: arquitetura e componentes.
- `docs/GOVERNANCA_INFRAESTRUTURA.md`: governança, estados de confiança e contrato de produção.
- `docs/DOCKER.md`: implantação e operação Docker/PostgreSQL.
- `docs/PIPELINE_DOCKER.md`: pipeline de implementação no servidor Docker.
- `docs/MANUTENCAO_APLICACAO.md`: rotina de manutenção técnica e funcional.
- `docs/REGRAS_NEGOCIO.md`: fórmulas e regras da folha.
- `docs/MANUAL_USUARIO.md`: operação do sistema.
- `docs/VALIDACAO.md`: testes e validações da release.
- `ops/INSTALL.md`: bootstrap, deploy root-owned e runner dedicado no `srvinfra`.

## Segurança

Para produção:

- use senhas e `SECRET_KEY` exclusivas;
- mantenha `.env` fora do Git;
- habilite HTTPS e `HTTPS_ONLY=true` atrás de um proxy reverso;
- restrinja banco e aplicação por firewall/rede;
- automatize backups e teste restauração;
- mantenha dependências e imagem base atualizadas;
- revise usuários e permissões periodicamente.

## Observação legal

As tabelas iniciais e o motor reproduzem o escopo definido para a aplicação, mas uso oficial exige revisão do responsável contábil/jurídico quanto a tabelas legais, calendários, feriados locais, convenções coletivas, benefícios, incidências e alterações posteriores.
