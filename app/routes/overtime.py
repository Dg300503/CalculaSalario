from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..locks import assert_not_used_by_closed_payroll, is_used_by_closed_payroll
from ..models import OvertimeRule
from ..security import ensure_role, flash, validate_csrf
from ..utils import bool_from_form, decimal_value, parse_date
from ..web import add_audit, render

router = APIRouter(prefix="/regras-horas-extras", tags=["Regras de horas extras"])


def _apply(rule: OvertimeRule, form) -> None:
    rule.name = str(form.get("name", "")).strip()
    if not rule.name:
        raise ValueError("Nome é obrigatório.")
    rule.valid_from = parse_date(form.get("valid_from"), required=True)
    rule.valid_to = parse_date(form.get("valid_to"))
    if rule.valid_to and rule.valid_to < rule.valid_from:
        raise ValueError("A data final não pode ser anterior à data inicial.")
    rule.common_tier1_limit = decimal_value(form.get("common_tier1_limit"))
    rule.common_tier2_limit = decimal_value(form.get("common_tier2_limit"))
    rule.common_tier1_rate = decimal_value(form.get("common_tier1_rate")) / 100
    rule.common_tier2_rate = decimal_value(form.get("common_tier2_rate")) / 100
    rule.common_tier3_rate = decimal_value(form.get("common_tier3_rate")) / 100
    rule.saturday_rate = decimal_value(form.get("saturday_rate")) / 100
    rule.sunday_rate = decimal_value(form.get("sunday_rate")) / 100
    values = [
        rule.common_tier1_limit,
        rule.common_tier2_limit,
        rule.common_tier1_rate,
        rule.common_tier2_rate,
        rule.common_tier3_rate,
        rule.saturday_rate,
        rule.sunday_rate,
    ]
    if any(value < 0 for value in values):
        raise ValueError("Limites e adicionais não podem ser negativos.")
    rule.active = bool_from_form(form.get("active"))
    rule.notes = str(form.get("notes", "")).strip() or None


@router.get("")
def list_rules(request: Request, db: Session = Depends(get_db)):
    rules = db.scalars(
        select(OvertimeRule).order_by(OvertimeRule.valid_from.desc())
    ).all()
    return render(
        request, "overtime/list.html", {"section": "overtime", "rules": rules}
    )


@router.get("/nova")
def new_rule_page(request: Request):
    ensure_role(request, "admin", "operator")
    rule = OvertimeRule(active=True, common_tier1_limit=20, common_tier2_limit=20)
    return render(
        request,
        "overtime/form.html",
        {"section": "overtime", "rule": rule, "mode": "create"},
    )


@router.post("/nova")
async def create_rule(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    rule = OvertimeRule()
    try:
        _apply(rule, form)
        db.add(rule)
        db.flush()
        add_audit(db, request, "create", "overtime_rule", rule.id, name=rule.name)
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma regra com essa data inicial."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "overtime/form.html",
            {
                "section": "overtime",
                "rule": rule,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Regra de horas extras cadastrada.", "success")
    return RedirectResponse("/regras-horas-extras", status_code=303)


@router.get("/{rule_id}/editar")
def edit_rule_page(rule_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    rule = db.get(OvertimeRule, rule_id)
    if not rule:
        raise HTTPException(404)
    if is_used_by_closed_payroll(db, "overtime_rule_id", rule.id):
        flash(
            request,
            "Esta regra foi usada por uma folha fechada. Crie uma nova versão com outra vigência.",
            "error",
        )
        return RedirectResponse("/regras-horas-extras", status_code=303)
    return render(
        request,
        "overtime/form.html",
        {"section": "overtime", "rule": rule, "mode": "edit"},
    )


@router.post("/{rule_id}/editar")
async def edit_rule(rule_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    rule = db.get(OvertimeRule, rule_id)
    if not rule:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        assert_not_used_by_closed_payroll(db, "overtime_rule_id", rule.id)
        _apply(rule, form)
        add_audit(db, request, "update", "overtime_rule", rule.id, name=rule.name)
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma regra com essa data inicial."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "overtime/form.html",
            {
                "section": "overtime",
                "rule": rule,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Regra de horas extras atualizada.", "success")
    return RedirectResponse("/regras-horas-extras", status_code=303)


@router.post("/{rule_id}/excluir")
async def delete_rule(rule_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    rule = db.get(OvertimeRule, rule_id)
    if not rule:
        raise HTTPException(404)
    try:
        assert_not_used_by_closed_payroll(db, "overtime_rule_id", rule.id)
        db.delete(rule)
        add_audit(db, request, "delete", "overtime_rule", rule_id, name=rule.name)
        db.commit()
        flash(request, "Regra excluída.", "success")
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        message = (
            str(exc)
            if isinstance(exc, ValueError)
            else "A regra está vinculada a folhas calculadas e não pode ser excluída."
        )
        flash(request, message, "error")
    return RedirectResponse("/regras-horas-extras", status_code=303)
