# CalculaSalario

## Stack

- Python 3.12.
- FastAPI e Uvicorn.
- SQLAlchemy 2 e Alembic.
- PostgreSQL 17 no Docker Compose; SQLite para desenvolvimento local e testes.
- Jinja2, HTML, CSS e JavaScript.
- OpenPyXL para importação e exportação de planilhas.
- Pytest e HTTPX para testes.

## Arquitetura

- `app/main.py`: criação e configuração da aplicação FastAPI.
- `app/routes/`: rotas HTML e API, separadas por domínio.
- `app/calculations.py`: regras e funções de cálculo da folha.
- `app/models.py`: modelos SQLAlchemy.
- `app/database.py`: conexão, sessões e configuração dos bancos.
- `app/templates/` e `app/static/`: interface web.
- `migrations/`: revisões do esquema gerenciadas pelo Alembic.
- `tests/`: testes automatizados.
- `scripts/`: configuração, importação, backup e tarefas operacionais.
- `docs/`: arquitetura, regras de negócio, operação e manutenção.

## Comandos

Instalar as dependências de desenvolvimento:

```bash
python -m pip install -r requirements-dev.txt
```

Preparar o ambiente local:

```bash
python scripts/prepare_env.py
```

Executar localmente:

```bash
python -m app
```

Executar os testes:

```bash
python -m pytest -q --cov=app --cov-report=term-missing --cov-fail-under=80
ruff check app tests scripts migrations
ruff format --check app tests scripts migrations
pip-audit -r requirements.txt
```

Aplicar e validar migrations:

```bash
alembic upgrade head
alembic check
```

Subir o ambiente Docker:

```bash
docker compose up -d --build
```

Validar o Docker Compose:

```bash
docker compose config --quiet
```

## Regras

- Todo trabalho deve começar em branch separada e ser integrado por Pull Request revisado.
- Mudanças de infraestrutura devem seguir `docs/GOVERNANCA_INFRAESTRUTURA.md` e registrar o estado como Verificado, Versionado, Pendente ou Obsoleto.
- Nunca declarar uma capacidade operacional como Verificada sem observação no host ou teste reproduzível com evidência.
- Preserve compatibilidade com Python 3.12.
- Mantenha as regras de negócio em funções pequenas e testáveis, preferencialmente em `app/calculations.py`.
- Ao alterar comportamento, adicione ou atualize testes em `tests/`.
- Antes de finalizar uma alteração, execute testes com cobertura mínima de 80%, Ruff e `pip-audit` conforme os comandos acima.
- Ao alterar modelos ou o esquema, execute também `alembic check`.
- Nunca altere migrations que possam ter sido aplicadas; crie uma nova revisão Alembic.
- Preserve o histórico das regras tributárias e de horas extras criando novas versões por vigência.
- Não permita que recálculos ou edições alterem retroativamente folhas fechadas e seus snapshots.
- Use transações SQLAlchemy nas operações de escrita e preserve as restrições de integridade.
- Mantenha autenticação, autorização por perfil e proteção CSRF em operações de escrita.
- Nunca versione `.env`, credenciais, chaves secretas, bancos locais, backups ou dados sensíveis.
- Não registre senhas, `SECRET_KEY` nem outras credenciais em logs.
- Para mudanças nas fórmulas, consulte `docs/REGRAS_NEGOCIO.md`; para estrutura, consulte `docs/ARQUITETURA.md`.
- Atualize a documentação quando uma mudança afetar configuração, operação, arquitetura ou regras de negócio.
