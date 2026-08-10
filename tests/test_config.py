from __future__ import annotations

from scripts.check_config import validate_environment


def test_development_requires_core_secrets():
    errors, warnings = validate_environment({"APP_ENV": "development", "DB_HOST": "db"})
    assert "SECRET_KEY não foi definida." in errors
    assert "ADMIN_PASSWORD não foi definida." in errors
    assert "DB_NAME não foi definida." in errors
    assert "DB_USER não foi definida." in errors
    assert "DB_PASSWORD não foi definida." in errors
    assert warnings == []


def test_production_rejects_example_credentials():
    errors, warnings = validate_environment(
        {
            "APP_ENV": "production",
            "SECRET_KEY": "substitua-por-uma-chave-aleatoria-longa",
            "ADMIN_PASSWORD": "admin123",
            "DB_HOST": "db",
            "DB_NAME": "folha",
            "DB_USER": "folha",
            "DB_PASSWORD": "troque-esta-senha-do-banco",
            "HTTPS_ONLY": "false",
        }
    )
    assert any("SECRET_KEY ainda usa" in item for item in errors)
    assert any("ADMIN_PASSWORD ainda usa" in item for item in errors)
    assert any("DB_PASSWORD ainda usa" in item for item in errors)
    assert warnings


def test_production_accepts_strong_configuration():
    errors, warnings = validate_environment(
        {
            "APP_ENV": "production",
            "SECRET_KEY": "s" * 48,
            "ADMIN_PASSWORD": "SenhaAdministradorSegura123",
            "DB_HOST": "db",
            "DB_NAME": "folha",
            "DB_USER": "folha",
            "DB_PASSWORD": "SenhaPostgresSegura123",
            "HTTPS_ONLY": "true",
        }
    )
    assert errors == []
    assert warnings == []
