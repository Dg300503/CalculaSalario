# Pipeline de Implementação no Docker

## 1. Objetivo

Este documento descreve a implantação do **CalculaSalario** em ambiente Docker, usando uma arquitetura com dois serviços principais:

- **Aplicação web**: Python + FastAPI + Uvicorn.
- **Banco de dados**: PostgreSQL com volume persistente.

> Estado atual do pacote gerado: a aplicação já lê a variável `DATABASE_URL` e possui suporte SQLAlchemy, mas o `docker-compose.yml` original ainda usa SQLite. Para produção, a migração do Compose para PostgreSQL é uma etapa obrigatória.

---

## 2. Stack utilizada

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- SQLAlchemy 2
- Starlette SessionMiddleware
- python-multipart
- python-dotenv
- itsdangerous

### Frontend

- HTML5
- Jinja2
- CSS3
- JavaScript

### Dados e relatórios

- PostgreSQL como banco recomendado para Docker/produção
- SQLite disponível para desenvolvimento local simples
- psycopg 3 para conexão PostgreSQL
- OpenPyXL para importação e exportação Excel

### Infraestrutura

- Docker
- Docker Compose
- Volumes persistentes
- Variáveis de ambiente por arquivo `.env`

---

## 3. Arquitetura recomendada

```text
Navegador
   |
   v
+-----------------------+
| Container: app        |
| FastAPI + Uvicorn     |
| Porta interna: 8000   |
+-----------+-----------+
            |
            | DATABASE_URL
            v
+-----------------------+
| Container: db         |
| PostgreSQL            |
| Porta interna: 5432   |
+-----------+-----------+
            |
            v
      Volume persistente
```

O PostgreSQL não precisa ter a porta 5432 publicada para a internet. A aplicação e o banco conversam pela rede interna criada pelo Docker Compose.

---

## 4. Estrutura esperada do projeto

```text
CalculaSalario/
├── app/
│   ├── routes/
│   ├── static/
│   ├── templates/
│   ├── calculations.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   ├── security.py
│   └── seed.py
├── scripts/
├── tests/
├── docs/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-postgres.txt
├── .env.example
└── README.md
```

---

## 5. Variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto. Ele não deve ser versionado no GitHub.

Exemplo:

```env
PORT=8000

POSTGRES_DB=calcula_salario
POSTGRES_USER=calcula_salario
POSTGRES_PASSWORD=troque-por-uma-senha-forte

DATABASE_URL=postgresql+psycopg://calcula_salario:troque-por-uma-senha-forte@db:5432/calcula_salario

SECRET_KEY=gere-uma-chave-longa-e-aleatoria
HTTPS_ONLY=false

ADMIN_USERNAME=admin
ADMIN_PASSWORD=troque-esta-senha
SEED_DEMO_DATA=false
```

Para gerar uma chave de sessão forte:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Nunca deixe em produção os valores padrão `admin123` ou a chave de exemplo. Ser humano já inventou senha ruim demais sem a nossa colaboração.

---

## 6. Dockerfile recomendado

O container da aplicação deve instalar também o driver PostgreSQL.

Exemplo:

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt requirements-postgres.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements-postgres.txt

COPY . .

RUN addgroup --system app \
    && adduser --system --ingroup app app \
    && chown -R app:app /app

USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 7. Docker Compose recomendado

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  app:
    build: .
    ports:
      - "${PORT:-8000}:8000"
    environment:
      DATABASE_URL: ${DATABASE_URL}
      SECRET_KEY: ${SECRET_KEY}
      HTTPS_ONLY: ${HTTPS_ONLY:-false}
      ADMIN_USERNAME: ${ADMIN_USERNAME:-admin}
      ADMIN_PASSWORD: ${ADMIN_PASSWORD}
      SEED_DEMO_DATA: ${SEED_DEMO_DATA:-false}
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

volumes:
  postgres_data:
```

---

## 8. Primeira implantação

### 8.1 Clonar o repositório

```bash
git clone https://github.com/Dg300503/CalculaSalario.git
cd CalculaSalario
```

### 8.2 Criar o `.env`

```bash
cp .env.example .env
```

Edite as credenciais antes de iniciar o ambiente.

### 8.3 Construir as imagens

```bash
docker compose build --pull
```

### 8.4 Subir os serviços

```bash
docker compose up -d
```

### 8.5 Conferir os containers

```bash
docker compose ps
```

### 8.6 Conferir logs da aplicação

```bash
docker compose logs -f app
```

### 8.7 Testar a aplicação

```bash
curl http://localhost:8000/api/health
```

Depois acesse no navegador:

```text
http://IP_DO_SERVIDOR:8000
```

---

## 9. Inicialização do banco

No código atual, `app.database.init_db()` utiliza `SQLAlchemy Base.metadata.create_all()` para criar tabelas ausentes durante a inicialização da aplicação.

Isso é suficiente para a primeira implantação e desenvolvimento, mas **não é uma estratégia adequada de migração de schema a longo prazo**.

Antes de mudanças estruturais em produção, deve ser adotado um sistema formal de migrations, preferencialmente **Alembic**.

Pipeline futura recomendada:

```text
PostgreSQL saudável
        |
        v
Executar migrations
        |
        v
Iniciar FastAPI/Uvicorn
```

---

## 10. Atualização da aplicação

Fluxo padrão:

```bash
git pull origin main
docker compose build --pull
docker compose up -d
```

Se houver alteração de schema, faça backup do banco **antes** de atualizar.

Depois da atualização:

```bash
docker compose ps
docker compose logs --tail=200 app
curl http://localhost:8000/api/health
```

---

## 11. Backup do PostgreSQL

Criar diretório de backups:

```bash
mkdir -p backups
```

Executar backup:

```bash
docker compose exec -T db pg_dump \
  -U "$POSTGRES_USER" \
  -d "$POSTGRES_DB" \
  -Fc > backups/calcula_salario_$(date +%Y%m%d_%H%M%S).dump
```

Uma alternativa sem depender das variáveis do shell é substituir explicitamente usuário e banco no comando.

---

## 12. Restauração do banco

Pare somente a aplicação para evitar gravações durante a restauração:

```bash
docker compose stop app
```

Restaure o backup:

```bash
docker compose exec -T db pg_restore \
  -U calcula_salario \
  -d calcula_salario \
  --clean \
  --if-exists < backups/ARQUIVO.dump
```

Depois:

```bash
docker compose start app
```

---

## 13. Pipeline recomendada de publicação

```text
1. Desenvolvimento em branch
2. Executar testes automatizados
3. Revisar regras de folha
4. Abrir Pull Request
5. Revisar alterações
6. Merge em main
7. Backup do banco de produção
8. git pull no servidor Docker
9. docker compose build
10. Executar migrations, quando existirem
11. docker compose up -d
12. Healthcheck
13. Teste funcional básico
14. Monitorar logs
```

Comandos de validação antes do merge:

```bash
python -m pytest
```

E para validar a imagem:

```bash
docker compose build
docker compose up -d
docker compose ps
curl http://localhost:8000/api/health
```

---

## 14. Checklist de produção

- [ ] Código completo versionado no GitHub.
- [ ] PostgreSQL configurado no `docker-compose.yml`.
- [ ] `psycopg` instalado na imagem.
- [ ] `.env` fora do Git.
- [ ] `SECRET_KEY` forte e permanente.
- [ ] Senha padrão do administrador alterada.
- [ ] `SEED_DEMO_DATA=false`.
- [ ] Volume PostgreSQL persistente.
- [ ] Rotina automática de backup configurada.
- [ ] Healthcheck da aplicação e do banco configurados.
- [ ] HTTPS configurado no proxy reverso antes de habilitar `HTTPS_ONLY=true`.
- [ ] Testes aprovados.
- [ ] Estratégia de migrations implementada antes de alterações recorrentes no schema.

---

## 15. Próximas melhorias de infraestrutura

1. Adicionar Alembic para migrations versionadas.
2. Adicionar GitHub Actions para testes automáticos.
3. Adicionar build automatizado da imagem Docker.
4. Adicionar proxy reverso com HTTPS, por exemplo Nginx, Traefik ou Caddy.
5. Automatizar backup e política de retenção.
6. Adicionar monitoramento de disponibilidade e uso de recursos.
7. Separar credenciais de produção usando Docker Secrets ou solução equivalente.
