from __future__ import annotations

from sqlalchemy import URL

from app.database import build_database_url, normalize_database_url


def test_normalize_legacy_postgres_urls():
    assert (
        normalize_database_url("postgres://user:pass@db:5432/folha")
        == "postgresql+psycopg://user:pass@db:5432/folha"
    )
    assert (
        normalize_database_url("postgresql://user:pass@db:5432/folha")
        == "postgresql+psycopg://user:pass@db:5432/folha"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@db:5432/folha")
        == "postgresql+psycopg://user:pass@db:5432/folha"
    )


def test_database_url_from_postgres_components_preserves_special_password():
    url = build_database_url(
        {
            "DB_HOST": "db",
            "DB_PORT": "5432",
            "DB_NAME": "folha",
            "DB_USER": "folha_user",
            "DB_PASSWORD": "senha@com:/caracteres",
        }
    )
    assert isinstance(url, URL)
    assert url.drivername == "postgresql+psycopg"
    assert url.host == "db"
    assert url.port == 5432
    assert url.database == "folha"
    assert url.username == "folha_user"
    assert url.password == "senha@com:/caracteres"


def test_database_url_rejects_incomplete_postgres_configuration():
    try:
        build_database_url({"DB_HOST": "db", "DB_NAME": "folha"})
    except RuntimeError as exc:
        message = str(exc)
    else:
        raise AssertionError("Configuração incompleta deveria falhar.")

    assert "DB_USER" in message
    assert "DB_PASSWORD" in message
