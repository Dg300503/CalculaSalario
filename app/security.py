from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from typing import Any

from fastapi import HTTPException, Request

PASSWORD_ALGORITHM = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 390_000


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "$".join(
        [
            PASSWORD_ALGORITHM,
            str(PASSWORD_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        ]
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_text, digest_text = encoded.split("$", 3)
        if algorithm != PASSWORD_ALGORITHM:
            return False
        iterations = int(iterations_text)
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_text.encode("ascii"))
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def get_csrf_token(request: Request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


def validate_csrf(request: Request, submitted_token: str | None) -> None:
    expected = request.session.get("csrf_token")
    if (
        not expected
        or not submitted_token
        or not hmac.compare_digest(expected, submitted_token)
    ):
        raise HTTPException(
            status_code=403,
            detail="Token de segurança inválido. Atualize a página e tente novamente.",
        )


def flash(request: Request, message: str, category: str = "info") -> None:
    flashes = request.session.get("flashes", [])
    flashes.append({"message": message, "category": category})
    request.session["flashes"] = flashes[-8:]


def pop_flashes(request: Request) -> list[dict[str, str]]:
    flashes = request.session.get("flashes", [])
    request.session["flashes"] = []
    return flashes


def ensure_role(request: Request, *roles: str) -> None:
    user = getattr(request.state, "user", None)
    if not user or user.role not in roles:
        raise HTTPException(
            status_code=403, detail="Você não possui permissão para esta operação."
        )


def audit_details(**values: Any) -> str:
    return json.dumps(values, ensure_ascii=False, default=str, sort_keys=True)
