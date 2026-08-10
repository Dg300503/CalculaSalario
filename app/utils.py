from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any


def decimal_value(value: Any, default: Decimal = Decimal("0")) -> Decimal:
    if value is None or value == "":
        return default
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    text = str(value).strip().replace("R$", "").replace(" ", "")
    if not text:
        return default
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Valor numérico inválido: {value}") from exc


def optional_decimal(value: Any) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    return decimal_value(value)


def integer_value(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(str(value).strip())
    except ValueError as exc:
        raise ValueError(f"Valor inteiro inválido: {value}") from exc


def parse_date(value: str | None, *, required: bool = False) -> date | None:
    if not value:
        if required:
            raise ValueError("Data obrigatória.")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Data inválida: {value}") from exc


def parse_month(value: str | None, *, required: bool = False) -> date | None:
    if not value:
        if required:
            raise ValueError("Competência obrigatória.")
        return None
    try:
        year, month = value.split("-", 1)
        return date(int(year), int(month), 1)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Competência inválida: {value}") from exc


def month_start(value: date) -> date:
    return date(value.year, value.month, 1)


def brl(value: Any) -> str:
    amount = decimal_value(value)
    formatted = f"{amount:,.2f}"
    formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def number_br(value: Any, places: int = 2) -> str:
    amount = decimal_value(value)
    formatted = f"{amount:,.{places}f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def percent(value: Any, places: int = 2) -> str:
    amount = decimal_value(value) * Decimal("100")
    return f"{number_br(amount, places)}%"


def date_br(value: date | datetime | None) -> str:
    if value is None:
        return "-"
    return value.strftime("%d/%m/%Y")


def month_br(value: date | None) -> str:
    if value is None:
        return "-"
    names = [
        "jan",
        "fev",
        "mar",
        "abr",
        "mai",
        "jun",
        "jul",
        "ago",
        "set",
        "out",
        "nov",
        "dez",
    ]
    return f"{names[value.month - 1]}/{str(value.year)[2:]}"


def iso_date(value: date | None) -> str:
    return value.isoformat() if value else ""


def iso_month(value: date | None) -> str:
    return value.strftime("%Y-%m") if value else ""


def bool_from_form(value: Any) -> bool:
    return str(value or "").lower() in {"1", "true", "on", "yes", "sim"}
