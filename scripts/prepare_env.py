from __future__ import annotations

import argparse
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / ".env"


def build_content() -> tuple[str, str]:
    admin_password = secrets.token_urlsafe(18)
    postgres_password = secrets.token_urlsafe(24)
    secret_key = secrets.token_urlsafe(48)
    content = f"""# Gerado por scripts/prepare_env.py. Não envie este arquivo ao Git.
COMPOSE_PROJECT_NAME=calcula-salario
APP_ENV=development
APP_PORT=8000
PORT=8000

SECRET_KEY={secret_key}
HTTPS_ONLY=false
ADMIN_USERNAME=admin
ADMIN_PASSWORD={admin_password}
SEED_DEMO_DATA=false

POSTGRES_DB=folha
POSTGRES_USER=folha
POSTGRES_PASSWORD={postgres_password}

WEB_CONCURRENCY=1
DB_CONNECT_TIMEOUT=10
DB_WAIT_TIMEOUT=60
DB_WAIT_INTERVAL=2
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_RECYCLE=1800
RUN_MIGRATIONS=true
SEED_ON_STARTUP=true
PROXY_HEADERS=true
FORWARDED_ALLOW_IPS=*
"""
    return content, admin_password


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gera um .env seguro para o Docker Compose."
    )
    parser.add_argument(
        "--force", action="store_true", help="Sobrescreve um .env existente."
    )
    args = parser.parse_args()

    if DESTINATION.exists() and not args.force:
        raise SystemExit(
            f"{DESTINATION} já existe. Use --force apenas se quiser substituí-lo."
        )

    content, admin_password = build_content()
    DESTINATION.write_text(content, encoding="utf-8", newline="\n")
    try:
        DESTINATION.chmod(0o600)
    except OSError:
        pass

    print(f"Arquivo criado: {DESTINATION}")
    print("Usuário inicial: admin")
    print(f"Senha inicial: {admin_password}")
    print("Guarde a senha e altere-a após o primeiro acesso.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
