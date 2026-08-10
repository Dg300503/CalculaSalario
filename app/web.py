from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from .models import AuditLog
from .security import audit_details, get_csrf_token, pop_flashes
from .utils import brl, date_br, iso_date, iso_month, month_br, number_br, percent

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))
templates.env.filters.update(
    {
        "brl": brl,
        "date_br": date_br,
        "month_br": month_br,
        "number_br": number_br,
        "percent": percent,
        "iso_date": iso_date,
        "iso_month": iso_month,
    }
)


def render(
    request: Request,
    name: str,
    context: dict[str, Any] | None = None,
    *,
    status_code: int = 200,
):
    base_context = {
        "request": request,
        "current_user": getattr(request.state, "user", None),
        "csrf_token": get_csrf_token(request),
        "flashes": pop_flashes(request),
    }
    if context:
        base_context.update(context)
    return templates.TemplateResponse(
        request=request,
        name=name,
        context=base_context,
        status_code=status_code,
    )


def add_audit(
    session: Session,
    request: Request,
    action: str,
    entity: str,
    entity_id: int | str | None,
    **details: Any,
) -> None:
    user = getattr(request.state, "user", None)
    session.add(
        AuditLog(
            user_id=user.id if user else None,
            action=action,
            entity=entity,
            entity_id=str(entity_id) if entity_id is not None else None,
            details=audit_details(**details) if details else None,
        )
    )
