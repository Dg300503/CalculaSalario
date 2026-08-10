from __future__ import annotations

import os
import sys
from collections.abc import Mapping

PRODUCTION_NAMES = {"prod", "production", "producao", "produção"}
INSECURE_MARKERS = {
    "admin123",
    "change-me",
    "changeme",
    "folha_dev_change_me",
    "troque-esta-chave-em-producao",
    "troque-esta-senha",
    "troque-esta-senha-do-banco",
    "substitua-por-uma-chave-aleatoria-longa",
    "substitua-por-uma-senha-forte-do-administrador",
    "substitua-por-uma-senha-forte-do-postgres",
}


def _is_true(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on", "sim"}


def validate_environment(environment: Mapping[str, str]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    app_env = environment.get("APP_ENV", "development").strip().lower()

    required = ["SECRET_KEY", "ADMIN_PASSWORD"]
    if environment.get("DB_HOST", "").strip():
        required.extend(["DB_NAME", "DB_USER", "DB_PASSWORD"])
    for name in required:
        if not environment.get(name, ""):
            errors.append(f"{name} não foi definida.")

    if app_env in PRODUCTION_NAMES:
        secret_key = environment.get("SECRET_KEY", "")
        admin_password = environment.get("ADMIN_PASSWORD", "")
        db_password = environment.get("DB_PASSWORD", "")
        values = {
            "SECRET_KEY": secret_key,
            "ADMIN_PASSWORD": admin_password,
            "DB_PASSWORD": db_password,
        }
        for name, value in values.items():
            if value.strip().lower() in INSECURE_MARKERS:
                errors.append(f"{name} ainda usa um valor de exemplo.")
        if len(secret_key) < 32:
            errors.append("SECRET_KEY deve ter pelo menos 32 caracteres em produção.")
        if len(admin_password) < 12:
            errors.append(
                "ADMIN_PASSWORD deve ter pelo menos 12 caracteres em produção."
            )
        if environment.get("DB_HOST", "").strip() and len(db_password) < 12:
            errors.append("DB_PASSWORD deve ter pelo menos 12 caracteres em produção.")
        if not _is_true(environment.get("HTTPS_ONLY")):
            warnings.append(
                "HTTPS_ONLY está desativado em produção; habilite-o quando o acesso externo usar HTTPS."
            )

    return errors, warnings


def main() -> int:
    errors, warnings = validate_environment(os.environ)
    for warning in warnings:
        print(f"Aviso: {warning}", file=sys.stderr)
    if errors:
        for error in errors:
            print(f"Erro de configuração: {error}", file=sys.stderr)
        return 1
    print("Configuração de ambiente validada.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
