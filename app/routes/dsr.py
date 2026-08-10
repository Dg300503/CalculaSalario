from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..locks import assert_not_used_by_closed_payroll, is_used_by_closed_payroll
from ..models import DsrCalendar
from ..security import ensure_role, flash, validate_csrf
from ..utils import integer_value, parse_month
from ..web import add_audit, render

router = APIRouter(prefix="/calendario-dsr", tags=["Calendário DSR"])


def _apply(calendar: DsrCalendar, form) -> None:
    competence = parse_month(form.get("competence"), required=True)
    workdays = integer_value(form.get("workdays"))
    rest = integer_value(form.get("sundays_holidays"))
    if workdays < 0 or rest < 0:
        raise ValueError("Dias úteis e domingos/feriados não podem ser negativos.")
    calendar.competence = competence
    calendar.workdays = workdays
    calendar.sundays_holidays = rest
    calendar.observation = str(form.get("observation", "")).strip() or None


@router.get("")
def list_dsr(request: Request, db: Session = Depends(get_db)):
    calendars = db.scalars(
        select(DsrCalendar).order_by(DsrCalendar.competence.desc())
    ).all()
    return render(request, "dsr/list.html", {"section": "dsr", "calendars": calendars})


@router.get("/novo")
def new_dsr_page(request: Request):
    ensure_role(request, "admin", "operator")
    return render(
        request,
        "dsr/form.html",
        {"section": "dsr", "calendar": DsrCalendar(), "mode": "create"},
    )


@router.post("/novo")
async def create_dsr(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    calendar = DsrCalendar()
    try:
        _apply(calendar, form)
        db.add(calendar)
        db.flush()
        add_audit(
            db,
            request,
            "create",
            "dsr_calendar",
            calendar.id,
            competence=calendar.competence,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe um calendário para esta competência."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "dsr/form.html",
            {
                "section": "dsr",
                "calendar": calendar,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Calendário DSR cadastrado.", "success")
    return RedirectResponse("/calendario-dsr", status_code=303)


@router.get("/{calendar_id}/editar")
def edit_dsr_page(calendar_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    calendar = db.get(DsrCalendar, calendar_id)
    if not calendar:
        raise HTTPException(404)
    if is_used_by_closed_payroll(db, "dsr_calendar_id", calendar.id):
        flash(
            request,
            "Este calendário foi usado por uma folha fechada. Crie outra competência para manter o histórico.",
            "error",
        )
        return RedirectResponse("/calendario-dsr", status_code=303)
    return render(
        request,
        "dsr/form.html",
        {"section": "dsr", "calendar": calendar, "mode": "edit"},
    )


@router.post("/{calendar_id}/editar")
async def edit_dsr(calendar_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    calendar = db.get(DsrCalendar, calendar_id)
    if not calendar:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        assert_not_used_by_closed_payroll(db, "dsr_calendar_id", calendar.id)
        _apply(calendar, form)
        add_audit(
            db,
            request,
            "update",
            "dsr_calendar",
            calendar.id,
            competence=calendar.competence,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe um calendário para esta competência."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "dsr/form.html",
            {
                "section": "dsr",
                "calendar": calendar,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Calendário DSR atualizado.", "success")
    return RedirectResponse("/calendario-dsr", status_code=303)


@router.post("/{calendar_id}/excluir")
async def delete_dsr(calendar_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    calendar = db.get(DsrCalendar, calendar_id)
    if not calendar:
        raise HTTPException(404)
    try:
        assert_not_used_by_closed_payroll(db, "dsr_calendar_id", calendar.id)
        db.delete(calendar)
        add_audit(
            db,
            request,
            "delete",
            "dsr_calendar",
            calendar_id,
            competence=calendar.competence,
        )
        db.commit()
        flash(request, "Calendário DSR excluído.", "success")
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        message = (
            str(exc)
            if isinstance(exc, ValueError)
            else "Este calendário está vinculado a folhas calculadas e não pode ser excluído."
        )
        flash(request, message, "error")
    return RedirectResponse("/calendario-dsr", status_code=303)
