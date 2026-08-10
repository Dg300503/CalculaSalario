from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..locks import assert_not_used_by_closed_payroll, is_used_by_closed_payroll
from ..models import (
    InssBracket,
    InssTable,
    IrrfBracket,
    IrrfReductionBracket,
    IrrfReductionTable,
    IrrfTable,
)
from ..security import ensure_role, flash, validate_csrf
from ..utils import (
    bool_from_form,
    decimal_value,
    integer_value,
    optional_decimal,
    parse_date,
)
from ..web import add_audit, render

router = APIRouter(prefix="/tabelas", tags=["Tabelas fiscais"])


@dataclass(frozen=True)
class TaxConfig:
    kind: str
    title: str
    section: str
    table_model: Any
    bracket_model: Any
    entity: str
    bracket_entity: str
    payroll_field: str


CONFIGS = {
    "inss": TaxConfig(
        "inss",
        "Tabelas do INSS",
        "tax_inss",
        InssTable,
        InssBracket,
        "inss_table",
        "inss_bracket",
        "inss_table_id",
    ),
    "irrf": TaxConfig(
        "irrf",
        "Tabelas do IRRF",
        "tax_irrf",
        IrrfTable,
        IrrfBracket,
        "irrf_table",
        "irrf_bracket",
        "irrf_table_id",
    ),
    "reducao-irrf": TaxConfig(
        "reducao-irrf",
        "Tabelas de redução do IRRF",
        "tax_reduction",
        IrrfReductionTable,
        IrrfReductionBracket,
        "irrf_reduction_table",
        "irrf_reduction_bracket",
        "irrf_reduction_table_id",
    ),
}


def _config(kind: str) -> TaxConfig:
    config = CONFIGS.get(kind)
    if not config:
        raise HTTPException(404)
    return config


def _apply_version(obj, form) -> None:
    obj.name = str(form.get("name", "")).strip()
    if not obj.name:
        raise ValueError("Nome é obrigatório.")
    obj.valid_from = parse_date(form.get("valid_from"), required=True)
    obj.valid_to = parse_date(form.get("valid_to"))
    if obj.valid_to and obj.valid_to < obj.valid_from:
        raise ValueError("A vigência final não pode ser anterior à inicial.")
    obj.source_url = str(form.get("source_url", "")).strip() or None
    obj.notes = str(form.get("notes", "")).strip() or None
    obj.active = bool_from_form(form.get("active"))


def _apply_bracket(kind: str, obj, form) -> None:
    obj.position = integer_value(form.get("position"))
    if obj.position <= 0:
        raise ValueError("A posição deve ser maior que zero.")
    if kind == "inss":
        obj.min_value = decimal_value(form.get("min_value"))
        obj.max_value = decimal_value(form.get("max_value"))
        obj.rate = decimal_value(form.get("rate")) / Decimal("100")
        obj.max_contribution = decimal_value(form.get("max_contribution"))
        if (
            obj.min_value < 0
            or obj.max_value <= obj.min_value
            or obj.rate < 0
            or obj.max_contribution < 0
        ):
            raise ValueError("Revise os limites, a alíquota e o valor máximo da faixa.")
    elif kind == "irrf":
        obj.min_value = decimal_value(form.get("min_value"))
        obj.max_value = optional_decimal(form.get("max_value"))
        obj.rate = decimal_value(form.get("rate")) / Decimal("100")
        obj.deduction = decimal_value(form.get("deduction"))
        if obj.min_value < 0 or (
            obj.max_value is not None and obj.max_value < obj.min_value
        ):
            raise ValueError("Os limites da faixa são inválidos.")
        if obj.rate < 0 or obj.deduction < 0:
            raise ValueError("Alíquota e parcela a deduzir não podem ser negativas.")
    else:
        obj.min_income = decimal_value(form.get("min_income"))
        obj.max_income = decimal_value(form.get("max_income"))
        obj.flat_cap = optional_decimal(form.get("flat_cap"))
        obj.formula_constant = optional_decimal(form.get("formula_constant"))
        factor_percent = optional_decimal(form.get("formula_factor"))
        obj.formula_factor = (
            factor_percent / Decimal("100") if factor_percent is not None else None
        )
        if obj.min_income < 0 or obj.max_income < obj.min_income:
            raise ValueError("Os limites de rendimento são inválidos.")
        has_flat = obj.flat_cap is not None
        has_formula = (
            obj.formula_constant is not None and obj.formula_factor is not None
        )
        if not has_flat and not has_formula:
            raise ValueError(
                "Informe um limite fixo ou a constante e o fator da fórmula."
            )
        if obj.flat_cap is not None and obj.flat_cap < 0:
            raise ValueError("O limite fixo não pode ser negativo.")


@router.get("/{kind}")
def list_versions(kind: str, request: Request, db: Session = Depends(get_db)):
    config = _config(kind)
    stmt = (
        select(config.table_model)
        .options(selectinload(config.table_model.brackets))
        .order_by(config.table_model.valid_from.desc())
    )
    versions = db.scalars(stmt).all()
    return render(
        request,
        "tax/list.html",
        {"section": config.section, "config": config, "versions": versions},
    )


@router.get("/{kind}/nova")
def new_version_page(kind: str, request: Request):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    obj = config.table_model(active=True)
    return render(
        request,
        "tax/version_form.html",
        {"section": config.section, "config": config, "version": obj, "mode": "create"},
    )


@router.post("/{kind}/nova")
async def create_version(kind: str, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    obj = config.table_model()
    try:
        _apply_version(obj, form)
        db.add(obj)
        db.flush()
        add_audit(
            db,
            request,
            "create",
            config.entity,
            obj.id,
            name=obj.name,
            valid_from=obj.valid_from,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma tabela com essa data inicial."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "tax/version_form.html",
            {
                "section": config.section,
                "config": config,
                "version": obj,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Tabela cadastrada. Agora inclua as faixas.", "success")
    return RedirectResponse(f"/tabelas/{kind}", status_code=303)


@router.get("/{kind}/{version_id}/editar")
def edit_version_page(
    kind: str, version_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    obj = db.get(config.table_model, version_id)
    if not obj:
        raise HTTPException(404)
    if is_used_by_closed_payroll(db, config.payroll_field, obj.id):
        flash(
            request,
            "Esta tabela foi usada por uma folha fechada. Crie uma nova versão com outra vigência.",
            "error",
        )
        return RedirectResponse(f"/tabelas/{kind}", status_code=303)
    return render(
        request,
        "tax/version_form.html",
        {"section": config.section, "config": config, "version": obj, "mode": "edit"},
    )


@router.post("/{kind}/{version_id}/editar")
async def edit_version(
    kind: str, version_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    obj = db.get(config.table_model, version_id)
    if not obj:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        assert_not_used_by_closed_payroll(db, config.payroll_field, obj.id)
        _apply_version(obj, form)
        add_audit(
            db,
            request,
            "update",
            config.entity,
            obj.id,
            name=obj.name,
            valid_from=obj.valid_from,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma tabela com essa data inicial."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "tax/version_form.html",
            {
                "section": config.section,
                "config": config,
                "version": obj,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Tabela atualizada.", "success")
    return RedirectResponse(f"/tabelas/{kind}", status_code=303)


@router.post("/{kind}/{version_id}/excluir")
async def delete_version(
    kind: str, version_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin")
    config = _config(kind)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    obj = db.get(config.table_model, version_id)
    if not obj:
        raise HTTPException(404)
    try:
        assert_not_used_by_closed_payroll(db, config.payroll_field, obj.id)
        db.delete(obj)
        add_audit(db, request, "delete", config.entity, version_id, name=obj.name)
        db.commit()
        flash(request, "Tabela excluída.", "success")
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        message = (
            str(exc)
            if isinstance(exc, ValueError)
            else "A tabela está vinculada a folhas calculadas e não pode ser excluída."
        )
        flash(request, message, "error")
    return RedirectResponse(f"/tabelas/{kind}", status_code=303)


@router.get("/{kind}/{version_id}/faixas/nova")
def new_bracket_page(
    kind: str, version_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    version = db.get(config.table_model, version_id)
    if not version:
        raise HTTPException(404)
    if is_used_by_closed_payroll(db, config.payroll_field, version.id):
        flash(
            request,
            "Esta tabela foi usada por uma folha fechada. Crie uma nova versão para alterar as faixas.",
            "error",
        )
        return RedirectResponse(f"/tabelas/{kind}", status_code=303)
    bracket = config.bracket_model(
        table_id=version_id, position=len(version.brackets) + 1
    )
    return render(
        request,
        "tax/bracket_form.html",
        {
            "section": config.section,
            "config": config,
            "version": version,
            "bracket": bracket,
            "mode": "create",
        },
    )


@router.post("/{kind}/{version_id}/faixas/nova")
async def create_bracket(
    kind: str, version_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    version = db.get(config.table_model, version_id)
    if not version:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    bracket = config.bracket_model(table_id=version_id)
    try:
        assert_not_used_by_closed_payroll(db, config.payroll_field, version.id)
        _apply_bracket(kind, bracket, form)
        db.add(bracket)
        db.flush()
        add_audit(
            db,
            request,
            "create",
            config.bracket_entity,
            bracket.id,
            table_id=version_id,
            position=bracket.position,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma faixa nessa posição."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "tax/bracket_form.html",
            {
                "section": config.section,
                "config": config,
                "version": version,
                "bracket": bracket,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Faixa cadastrada.", "success")
    return RedirectResponse(f"/tabelas/{kind}", status_code=303)


@router.get("/{kind}/faixas/{bracket_id}/editar")
def edit_bracket_page(
    kind: str, bracket_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    bracket = db.get(config.bracket_model, bracket_id)
    if not bracket:
        raise HTTPException(404)
    version = db.get(config.table_model, bracket.table_id)
    if is_used_by_closed_payroll(db, config.payroll_field, version.id):
        flash(
            request,
            "Esta tabela foi usada por uma folha fechada. Crie uma nova versão para alterar as faixas.",
            "error",
        )
        return RedirectResponse(f"/tabelas/{kind}", status_code=303)
    return render(
        request,
        "tax/bracket_form.html",
        {
            "section": config.section,
            "config": config,
            "version": version,
            "bracket": bracket,
            "mode": "edit",
        },
    )


@router.post("/{kind}/faixas/{bracket_id}/editar")
async def edit_bracket(
    kind: str, bracket_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    config = _config(kind)
    bracket = db.get(config.bracket_model, bracket_id)
    if not bracket:
        raise HTTPException(404)
    version = db.get(config.table_model, bracket.table_id)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        assert_not_used_by_closed_payroll(db, config.payroll_field, version.id)
        _apply_bracket(kind, bracket, form)
        add_audit(
            db,
            request,
            "update",
            config.bracket_entity,
            bracket.id,
            table_id=bracket.table_id,
            position=bracket.position,
        )
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma faixa nessa posição."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "tax/bracket_form.html",
            {
                "section": config.section,
                "config": config,
                "version": version,
                "bracket": bracket,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Faixa atualizada.", "success")
    return RedirectResponse(f"/tabelas/{kind}", status_code=303)


@router.post("/{kind}/faixas/{bracket_id}/excluir")
async def delete_bracket(
    kind: str, bracket_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin")
    config = _config(kind)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    bracket = db.get(config.bracket_model, bracket_id)
    if not bracket:
        raise HTTPException(404)
    try:
        assert_not_used_by_closed_payroll(db, config.payroll_field, bracket.table_id)
        db.delete(bracket)
        add_audit(
            db,
            request,
            "delete",
            config.bracket_entity,
            bracket_id,
            table_id=bracket.table_id,
        )
        db.commit()
        flash(request, "Faixa excluída.", "success")
    except (IntegrityError, ValueError) as exc:
        db.rollback()
        message = (
            str(exc)
            if isinstance(exc, ValueError)
            else "A faixa está vinculada a uma tabela em uso."
        )
        flash(request, message, "error")
    return RedirectResponse(f"/tabelas/{kind}", status_code=303)
