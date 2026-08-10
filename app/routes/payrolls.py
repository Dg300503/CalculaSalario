from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..calculations import BusinessRuleError, apply_calculation
from ..database import get_db
from ..models import Employee, Payroll
from ..security import ensure_role, flash, validate_csrf
from ..utils import (
    decimal_value,
    integer_value,
    optional_decimal,
    parse_date,
    parse_month,
)
from ..web import add_audit, render

router = APIRouter(prefix="/folhas", tags=["Folhas de pagamento"])
export_router = APIRouter(tags=["Folhas de pagamento"])


def _next_payment_date(competence: date) -> date:
    if competence.month == 12:
        return date(competence.year + 1, 1, 5)
    return date(competence.year, competence.month + 1, 5)


def _apply_form(payroll: Payroll, form) -> None:
    payroll.employee_id = integer_value(form.get("employee_id"))
    if payroll.employee_id <= 0:
        raise ValueError("Selecione um funcionário.")
    payroll.competence = parse_month(form.get("competence"), required=True)
    payroll.payment_date = parse_date(form.get("payment_date"), required=True)
    if payroll.payment_date < payroll.competence:
        raise ValueError("A data de pagamento não pode ser anterior à competência.")
    payroll.common_hours = decimal_value(form.get("common_hours"))
    payroll.common_minutes = integer_value(form.get("common_minutes"))
    payroll.saturday_hours = decimal_value(form.get("saturday_hours"))
    payroll.saturday_minutes = integer_value(form.get("saturday_minutes"))
    payroll.sunday_hours = decimal_value(form.get("sunday_hours"))
    payroll.sunday_minutes = integer_value(form.get("sunday_minutes"))
    payroll.transport_discount_override = optional_decimal(
        form.get("transport_discount_override")
    )
    payroll.food_basket_discount_override = optional_decimal(
        form.get("food_basket_discount_override")
    )
    payroll.health_plan_discount_override = optional_decimal(
        form.get("health_plan_discount_override")
    )
    payroll.other_discounts = decimal_value(form.get("other_discounts"))
    payroll.advance = decimal_value(form.get("advance"))
    payroll.notes = str(form.get("notes", "")).strip() or None


def _employees(db: Session):
    return db.scalars(
        select(Employee).where(Employee.active.is_(True)).order_by(Employee.name)
    ).all()


def _payroll_query(
    employee_id: int | None = None, competence: date | None = None, status: str = ""
):
    stmt = select(Payroll).options(joinedload(Payroll.employee))
    if employee_id:
        stmt = stmt.where(Payroll.employee_id == employee_id)
    if competence:
        stmt = stmt.where(Payroll.competence == competence)
    if status in {"draft", "closed"}:
        stmt = stmt.where(Payroll.status == status)
    return stmt.order_by(
        Payroll.competence.desc(), Payroll.employee_name_snapshot, Payroll.id
    )


@router.get("")
def list_payrolls(
    request: Request,
    employee_id: int | None = None,
    competence: str = "",
    status: str = "",
    db: Session = Depends(get_db),
):
    competence_date = None
    if competence:
        try:
            competence_date = parse_month(competence)
        except ValueError:
            flash(request, "Competência de filtro inválida.", "error")
    payrolls = (
        db.scalars(_payroll_query(employee_id, competence_date, status)).unique().all()
    )
    total = sum(
        (item.payment_amount or Decimal("0") for item in payrolls), Decimal("0")
    )
    return render(
        request,
        "payrolls/list.html",
        {
            "section": "payrolls",
            "payrolls": payrolls,
            "employees": _employees(db),
            "filter_employee_id": employee_id,
            "filter_competence": competence,
            "filter_status": status,
            "total": total,
        },
    )


@router.get("/nova")
def new_payroll_page(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    latest_competence = db.scalar(
        select(Payroll.competence).order_by(Payroll.competence.desc()).limit(1)
    )
    competence = latest_competence or date(date.today().year, date.today().month, 1)
    payroll = Payroll(
        competence=competence,
        payment_date=_next_payment_date(competence),
        common_hours=0,
        saturday_hours=0,
        sunday_hours=0,
        other_discounts=0,
        advance=0,
        status="draft",
    )
    return render(
        request,
        "payrolls/form.html",
        {
            "section": "payrolls",
            "payroll": payroll,
            "employees": _employees(db),
            "mode": "create",
        },
    )


@router.post("/nova")
async def create_payroll(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    payroll = Payroll(status="draft")
    try:
        _apply_form(payroll, form)
        db.add(payroll)
        db.flush()
        apply_calculation(db, payroll)
        add_audit(
            db,
            request,
            "create",
            "payroll",
            payroll.id,
            employee_id=payroll.employee_id,
            competence=payroll.competence,
        )
        db.commit()
    except (ValueError, BusinessRuleError, IntegrityError) as exc:
        db.rollback()
        if isinstance(exc, IntegrityError):
            message = "Já existe uma folha para este funcionário e competência."
        else:
            message = str(exc)
        flash(request, message, "error")
        return render(
            request,
            "payrolls/form.html",
            {
                "section": "payrolls",
                "payroll": payroll,
                "employees": _employees(db),
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Folha criada e calculada.", "success")
    return RedirectResponse(f"/folhas/{payroll.id}", status_code=303)


def _get_payroll(db: Session, payroll_id: int) -> Payroll:
    stmt = (
        select(Payroll)
        .where(Payroll.id == payroll_id)
        .options(
            joinedload(Payroll.employee),
            joinedload(Payroll.overtime_rule),
            joinedload(Payroll.dsr_calendar),
            joinedload(Payroll.inss_table),
            joinedload(Payroll.irrf_table),
            joinedload(Payroll.irrf_reduction_table),
            joinedload(Payroll.tax_parameter_set),
        )
    )
    payroll = db.scalars(stmt).unique().first()
    if not payroll:
        raise HTTPException(404)
    return payroll


@router.get("/{payroll_id}")
def payroll_detail(payroll_id: int, request: Request, db: Session = Depends(get_db)):
    payroll = _get_payroll(db, payroll_id)
    return render(
        request, "payrolls/detail.html", {"section": "payrolls", "payroll": payroll}
    )


@router.get("/{payroll_id}/editar")
def edit_payroll_page(payroll_id: int, request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    payroll = _get_payroll(db, payroll_id)
    if payroll.status == "closed":
        flash(request, "A folha está fechada. Reabra-a antes de editar.", "error")
        return RedirectResponse(f"/folhas/{payroll_id}", status_code=303)
    return render(
        request,
        "payrolls/form.html",
        {
            "section": "payrolls",
            "payroll": payroll,
            "employees": _employees(db),
            "mode": "edit",
        },
    )


@router.post("/{payroll_id}/editar")
async def edit_payroll(
    payroll_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    payroll = db.get(Payroll, payroll_id)
    if not payroll:
        raise HTTPException(404)
    if payroll.status == "closed":
        raise HTTPException(409, detail="A folha está fechada.")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        _apply_form(payroll, form)
        apply_calculation(db, payroll)
        add_audit(
            db,
            request,
            "update",
            "payroll",
            payroll.id,
            employee_id=payroll.employee_id,
            competence=payroll.competence,
        )
        db.commit()
    except (ValueError, BusinessRuleError, IntegrityError) as exc:
        db.rollback()
        message = (
            "Já existe uma folha para este funcionário e competência."
            if isinstance(exc, IntegrityError)
            else str(exc)
        )
        flash(request, message, "error")
        return render(
            request,
            "payrolls/form.html",
            {
                "section": "payrolls",
                "payroll": payroll,
                "employees": _employees(db),
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Folha atualizada e recalculada.", "success")
    return RedirectResponse(f"/folhas/{payroll.id}", status_code=303)


@router.post("/{payroll_id}/recalcular")
async def recalculate_payroll(
    payroll_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    payroll = db.get(Payroll, payroll_id)
    if not payroll:
        raise HTTPException(404)
    try:
        apply_calculation(db, payroll)
        add_audit(db, request, "recalculate", "payroll", payroll.id)
        db.commit()
        flash(request, "Folha recalculada.", "success")
    except BusinessRuleError as exc:
        db.rollback()
        flash(request, str(exc), "error")
    return RedirectResponse(f"/folhas/{payroll_id}", status_code=303)


@router.post("/{payroll_id}/fechar")
async def close_payroll(
    payroll_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    payroll = db.get(Payroll, payroll_id)
    if not payroll:
        raise HTTPException(404)
    if payroll.status == "closed":
        flash(request, "A folha já está fechada e não foi recalculada.", "info")
        return RedirectResponse(f"/folhas/{payroll_id}", status_code=303)
    try:
        apply_calculation(db, payroll)
        payroll.status = "closed"
        add_audit(db, request, "close", "payroll", payroll.id)
        db.commit()
        flash(
            request,
            "Folha fechada. Os valores calculados ficaram preservados.",
            "success",
        )
    except BusinessRuleError as exc:
        db.rollback()
        flash(request, str(exc), "error")
    return RedirectResponse(f"/folhas/{payroll_id}", status_code=303)


@router.post("/{payroll_id}/reabrir")
async def reopen_payroll(
    payroll_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    payroll = db.get(Payroll, payroll_id)
    if not payroll:
        raise HTTPException(404)
    payroll.status = "draft"
    add_audit(db, request, "reopen", "payroll", payroll.id)
    db.commit()
    flash(request, "Folha reaberta para edição.", "success")
    return RedirectResponse(f"/folhas/{payroll_id}", status_code=303)


@router.post("/{payroll_id}/excluir")
async def delete_payroll(
    payroll_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    payroll = db.get(Payroll, payroll_id)
    if not payroll:
        raise HTTPException(404)
    if payroll.status == "closed" and request.state.user.role != "admin":
        raise HTTPException(
            403, detail="Somente administradores podem excluir folhas fechadas."
        )
    db.delete(payroll)
    add_audit(
        db,
        request,
        "delete",
        "payroll",
        payroll_id,
        employee_id=payroll.employee_id,
        competence=payroll.competence,
    )
    db.commit()
    flash(request, "Folha excluída.", "success")
    return RedirectResponse("/folhas", status_code=303)


@export_router.get("/folhas-exportar.xlsx")
def export_xlsx(
    request: Request,
    employee_id: int | None = None,
    competence: str = "",
    status: str = "",
    db: Session = Depends(get_db),
):
    competence_date = parse_month(competence) if competence else None
    payrolls = (
        db.scalars(_payroll_query(employee_id, competence_date, status)).unique().all()
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Folha de Pagamentos"
    headers = [
        "Funcionário",
        "Competência",
        "Data pagamento",
        "HR Comum",
        "Minutos Comum",
        "HE COMUM",
        "HR Sábado",
        "Minutos Sábado",
        "HE SÁBADO",
        "HR Domingo",
        "Minutos Domingo",
        "HE DOMINGO",
        "Salário Bruto",
        "Salário Bruto c/ HE",
        "Desconto Transporte",
        "FAIXA IRRF",
        "Parcela deduzida",
        "Desconto IRRF",
        "FAIXA INSS",
        "Desconto INSS",
        "Cesta Básica",
        "Plano de Saúde",
        "Outros Descontos",
        "VALOR HE 60",
        "VALOR HE 65",
        "VALOR HE 85",
        "VALOR HE COMUM",
        "VALOR HE SÁBADO",
        "VALOR HE DOMINGO",
        "TOTAL HE",
        "Salário C/ Desconto INSS",
        "Salário Com Descontos",
        "Adiantamento",
        "Pagamento",
    ]
    header_fill = PatternFill("solid", fgColor="1F4E78")
    for col, title in enumerate(headers, 1):
        cell = ws.cell(1, col, title)
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
    currency_columns = set(range(13, 35)) - {16, 19}
    percent_columns = {16, 19}
    for row_index, item in enumerate(payrolls, 2):
        values = [
            item.employee_name_snapshot or item.employee.name,
            item.competence,
            item.payment_date,
            item.common_hours,
            item.common_minutes,
            item.common_hours_total,
            item.saturday_hours,
            item.saturday_minutes,
            item.saturday_hours_total,
            item.sunday_hours,
            item.sunday_minutes,
            item.sunday_hours_total,
            item.gross_salary_snapshot,
            item.gross_with_he,
            item.transport_discount_snapshot,
            item.irrf_rate,
            item.irrf_deduction,
            item.irrf_discount,
            item.inss_rate,
            item.inss_discount,
            item.food_basket_discount_snapshot,
            item.health_plan_discount_snapshot,
            item.other_discounts,
            item.he_60_value,
            item.he_65_value,
            item.he_85_value,
            item.common_he_value,
            item.saturday_he_value,
            item.sunday_he_value,
            item.total_he,
            item.salary_after_inss,
            item.net_before_advance,
            item.advance,
            item.payment_amount,
        ]
        for col_index, value in enumerate(values, 1):
            if isinstance(value, Decimal):
                value = float(value)
            cell = ws.cell(row_index, col_index, value)
            if col_index in currency_columns:
                cell.number_format = "R$ #,##0.00;[Red](R$ #,##0.00);-"
            elif col_index in percent_columns:
                cell.number_format = "0.00%"
            elif col_index == 2:
                cell.number_format = "mmm/yy"
            elif col_index == 3:
                cell.number_format = "dd/mm/yyyy"
            elif 4 <= col_index <= 12:
                cell.number_format = "0.000"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:AH{max(1, len(payrolls) + 1)}"
    ws.row_dimensions[1].height = 42
    for index, title in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(index)].width = max(
            12, min(24, len(title) + 3)
        )

    refs = wb.create_sheet("Referências")
    refs.append(
        [
            "Registro",
            "INSS",
            "IRRF",
            "Redução IRRF",
            "Parâmetros",
            "Regra HE",
            "Calendário DSR",
        ]
    )
    for item in payrolls:
        refs.append(
            [
                item.id,
                item.inss_table_id,
                item.irrf_table_id,
                item.irrf_reduction_table_id,
                item.tax_parameter_set_id,
                item.overtime_rule_id,
                item.dsr_calendar_id,
            ]
        )

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    filename = f"folha_pagamentos_{competence or 'completa'}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
