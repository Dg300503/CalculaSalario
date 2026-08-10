from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def normalize_database_url(value: str) -> str:
    """Normaliza URLs antigas do PostgreSQL para o driver Psycopg 3."""

    value = value.strip()
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value.removeprefix("postgres://")
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value.removeprefix("postgresql://")
    return value


def _mapping_int(environment: Mapping[str, str], name: str, default: int) -> int:
    raw = environment.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} deve ser um número inteiro.") from exc


def _env_int(name: str, default: int, *, minimum: int = 0) -> int:
    value = _mapping_int(os.environ, name, default)
    if value < minimum:
        raise RuntimeError(f"{name} deve ser maior ou igual a {minimum}.")
    return value


def build_database_url(environment: Mapping[str, str] | None = None) -> URL:
    """Monta a URL por ``DATABASE_URL``, componentes ``DB_*`` ou SQLite.

    Usar ``URL.create`` evita quebrar a conexão quando usuário ou senha têm
    caracteres como ``@``, ``:`` e ``/``. ``DATABASE_URL`` continua sendo
    aceito para provedores externos e execuções fora do Docker Compose.
    """

    env = environment if environment is not None else os.environ
    raw_url = env.get("DATABASE_URL", "").strip()
    if raw_url:
        return make_url(normalize_database_url(raw_url))

    db_host = env.get("DB_HOST", "").strip()
    if db_host:
        required = {
            "DB_NAME": env.get("DB_NAME", "").strip(),
            "DB_USER": env.get("DB_USER", "").strip(),
            "DB_PASSWORD": env.get("DB_PASSWORD", ""),
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise RuntimeError(
                "Configuração PostgreSQL incompleta. Defina: "
                + ", ".join(sorted(missing))
            )
        port = _mapping_int(env, "DB_PORT", 5432)
        if port <= 0:
            raise RuntimeError("DB_PORT deve ser maior que zero.")

        return URL.create(
            drivername="postgresql+psycopg",
            username=required["DB_USER"],
            password=required["DB_PASSWORD"],
            host=db_host,
            port=port,
            database=required["DB_NAME"],
        )

    return make_url(f"sqlite:///{DATA_DIR / 'folha.db'}")


DATABASE_URL = build_database_url()
IS_SQLITE = DATABASE_URL.get_backend_name() == "sqlite"

connect_args: dict[str, object] = {}
engine_options: dict[str, object] = {
    "future": True,
    "pool_pre_ping": True,
}

if IS_SQLITE:
    connect_args["check_same_thread"] = False
else:
    connect_args["connect_timeout"] = _env_int("DB_CONNECT_TIMEOUT", 10, minimum=1)
    connect_args["application_name"] = os.getenv(
        "DB_APPLICATION_NAME", "calcula-salario"
    )
    engine_options.update(
        pool_size=_env_int("DB_POOL_SIZE", 5, minimum=1),
        max_overflow=_env_int("DB_MAX_OVERFLOW", 10, minimum=0),
        pool_recycle=_env_int("DB_POOL_RECYCLE", 1800, minimum=1),
    )

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    **engine_options,
)

if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database() -> None:
    """Executa uma consulta mínima usada pelos healthchecks."""

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def init_db() -> None:
    """Cria o esquema no modo local; o Docker usa migrações Alembic."""

    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
