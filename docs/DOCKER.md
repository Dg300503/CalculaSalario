# Implantação com Docker e PostgreSQL

## Visão geral

O `docker-compose.yml` inicia:

- `app`: aplicação FastAPI/Uvicorn executada por usuário não privilegiado;
- `db`: PostgreSQL com healthcheck e armazenamento persistente;
- volume `postgres_data`: arquivos persistentes do PostgreSQL.

O banco não publica a porta `5432` no host. Ele fica acessível apenas aos serviços da rede do Compose.

## Primeira inicialização

Gere um `.env` com segredos aleatórios:

```bash
python scripts/prepare_env.py
```

O comando mostra a senha inicial do administrador e não sobrescreve um arquivo existente. Como alternativa, copie `.env.example` para `.env` e substitua todos os valores de exemplo. Depois:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f app db
```

A ordem de inicialização é:

1. o PostgreSQL cria ou abre o volume existente;
2. o healthcheck do banco precisa ficar saudável;
3. o entrypoint valida os segredos e campos obrigatórios;
4. a aplicação confirma a conexão com `SELECT 1`;
5. o Alembic aplica todas as revisões pendentes;
6. o administrador e as tabelas iniciais são verificados de forma idempotente;
7. o Uvicorn começa a aceitar requisições.

## Comandos operacionais

```bash
# Estado dos serviços
docker compose ps

# Logs
docker compose logs -f app db

# Reiniciar apenas a aplicação
docker compose restart app

# Parar sem apagar dados
docker compose down

# Atualizar imagem e aplicar migrações pendentes
docker compose up -d --build

# Revisão atual do banco
docker compose exec app alembic current

# Histórico das migrações
docker compose exec app alembic history
```

## Backup

```bash
python scripts/docker_db.py backup
```

O arquivo é salvo em `backups/folha_postgres_AAAAMMDD_HHMMSS.backup` no formato custom do `pg_dump`.

Um destino específico também pode ser informado:

```bash
python scripts/docker_db.py backup --output /caminho/folha.backup
```

## Restauração

```bash
python scripts/docker_db.py restore backups/folha_postgres_AAAAMMDD_HHMMSS.backup
```

O script interrompe `app`, executa `pg_restore --clean --if-exists`, remove o arquivo temporário do contêiner e inicia a aplicação novamente. A restauração é destrutiva para o conteúdo atual do banco.

## Banco externo

Fora do Compose, configure uma URL SQLAlchemy:

```env
DATABASE_URL=postgresql+psycopg://usuario:senha@servidor:5432/folha
```

Também são normalizados os prefixos `postgres://` e `postgresql://`. Quando a senha possui caracteres especiais, prefira os campos `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASSWORD`, pois a aplicação monta a URL sem concatenação insegura.

## Produção

Antes de expor o sistema:

- use segredos exclusivos e fortes;
- defina `SEED_DEMO_DATA=false`;
- publique a aplicação atrás de um proxy HTTPS e use `HTTPS_ONLY=true`;
- limite `FORWARDED_ALLOW_IPS` ao proxy conhecido;
- ajuste `WEB_CONCURRENCY`, `DB_POOL_SIZE` e `DB_MAX_OVERFLOW` em conjunto;
- automatize backups e teste a restauração periodicamente;
- monitore `/api/health`, logs, espaço do volume e conexões do banco;
- não use `docker compose down -v` em produção, pois o `-v` remove o volume do PostgreSQL.

## Desenvolvimento e limpeza total

Para descartar deliberadamente os contêineres e o banco de desenvolvimento:

```bash
docker compose down -v
```

Esse comando apaga o volume e deve ser usado somente em ambientes descartáveis, sem dados que precisem ser preservados.
