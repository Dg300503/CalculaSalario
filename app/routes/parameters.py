from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..locks import assert_not_used_by_closed_payroll, is_used_by_closed_payroll
from ..models import TaxParameterSet
from ..security import ensure_role, flash, validate_csrf
from ..utils import bool_from_form, decimal_value, parse_date
from ..web import add_audit, render

router = APIRouter(prefix="/tabelas/parametros-irrf", tags=["Parâmetros IRRF"])


def _apply(obj: TaxParameterSet, form) -> None:
    obj.name = str(form.get("name", "")).strip()
    if not obj.name:
        raise ValueError("Nome é obrigatório.")
    obj.valid_from = parse_date(form.get("valid_from"), required=True)
    obj.valid_to = parse_date(form.get("valid_to"))
    if obj.valid_to and obj.valid_to < obj.valid_from:
        raise ValueError("A vigência final não pode ser anterior à inicial.")
    obj.dependent_deduction = decimal_value(form.get("dependent_deduction"))
    obj.simplified_discount_limit = decimal_value(form.get("simplified_discount_limit"))
    if obj.dependent_deduction < 0 or obj.simplified_discount_limit < 0:
        raise ValueError("Os valores não podem ser negativos.")
    obj.source_url = str(form.get("source_url", "")).strip() or None
    obj.notes = str(form.get("notes", "")).strip() or None
    obj.active = bool_from_form(form.get("active"))


@router.get("")
def list_parameters(request: Request, db: Session = Depends(get_db)):
    items = db.scalars(
        select(TaxParameterSet).order_by(TaxParameterSet.valid_from.desc())
    ).all()
    return render(
        request, "parameters/list.html", {"section": "tax_parameters", "items": items}
    )


@router.get("/novo")
def new_page(request: Request):
    ensure_role(request, "admin", "operator")
    return render(
        request,
        "parameters/form.html",
        {
            "section": "tax_parameters",
            "item": TaxParameterSet(active=True),
            "mode": "create",
        },
    )


@router.post("/novo")
async def create(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    item = TaxParameterSet()
    try:
        _apply(item, form)
        db.add(item)
        db.flush()
        add_audit(db, request, "create", "tax_parameter_set", item.id, name=item.name)
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe um conjunto com essa data inicial."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "parameters/form.html",
            {
                "section": "tax_parameters",
                "item": item,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Parâmetros cadastrados.", "success")
    return RedirectResponse("/tabelas/parametros-irrf", status_code=303)


@router.get("/{item_id}/editar")
def edit_page(item_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    item = db.get(TaxParameterSet, item_id)
    if not item:
        raise HTTPException(404)
    if is_used_by_closed_payroll(db, "tax_parameter_set_id", item.id):
        flash(
            request,
            "Estes parâmetros foram usados por uma folha fechada. Crie um novo conjunto com outra vigência.",
            "error",
        )
        return RedirectResponse("/tabelas/parametros-irrf", status_code=303)
    return render(
        request,
        "parameters/form.html",
        {"section": "tax_parameters", "item": item, "mode": "edit"},
    )


@router.post("/{item_id}/editar")
async def edit(item_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    item = db.get(TaxParameterSet, item_id)
    if not item:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        assert_not_used_by_closed_payroll(db, "tax_parameter_set_id", item.id)
        _apply(item, form)
        add_audit(db, request, "update", "tax_parameter_set", item.id, name=item.name)
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe um conjunto com essa data inicial."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "parameters/form.html",
            {
                "section": "tax_parameters",
                "item": item,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Parâmetros atualizados.", "success")
    return RedirectResponse("/tabelas/parametros-irrf", status_code=303)


@router.post("/{item_id}/excluir")
async def delete(item_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    item = db.get(TaxParameterSet, item_id)
    if not item:
        raise HTTPException(404)
    try:
        assert_not_used_by_closed_payroll(db, "tax_parameter_set_id", item.id)
        db.delete(item)
        add_audit(db, request, "delete", "tax_parameter_set", item_id, name=item.name)
        db.commit()
        flash(request, "Parâmetros excluídos.", "success")
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        message = (
            str(exc)
            if isinstance(exc, ValueError)
            else "Os parâmetros estão vinculados a folhas calculadas e não podem ser excluídos."
        )
        flash(request, message, "error")
    return RedirectResponse("/tabelas/parametros-irrf", status_code=303)
