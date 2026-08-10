from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Employee
from ..security import ensure_role, flash, validate_csrf
from ..utils import bool_from_form, decimal_value, integer_value
from ..web import add_audit, render

router = APIRouter(prefix="/funcionarios", tags=["Funcionários"])


def _apply_form(employee: Employee, form) -> None:
    name = str(form.get("name", "")).strip()
    if not name:
        raise ValueError("Nome é obrigatório.")
    monthly_hours = decimal_value(form.get("monthly_hours"))
    salary = decimal_value(form.get("gross_salary"))
    dependents = integer_value(form.get("dependents"))
    if salary < 0:
        raise ValueError("Salário bruto não pode ser negativo.")
    if monthly_hours <= 0:
        raise ValueError("Jornada mensal deve ser maior que zero.")
    if dependents < 0:
        raise ValueError("Quantidade de dependentes não pode ser negativa.")
    employee.registration_code = str(form.get("registration_code", "")).strip() or None
    employee.name = name
    employee.cpf = str(form.get("cpf", "")).strip() or None
    employee.job_title = str(form.get("job_title", "")).strip() or None
    employee.gross_salary = salary
    employee.monthly_hours = monthly_hours
    employee.dependents = dependents
    employee.legal_irrf_deductions = decimal_value(form.get("legal_irrf_deductions"))
    employee.transport_discount = decimal_value(form.get("transport_discount"))
    employee.food_basket_discount = decimal_value(form.get("food_basket_discount"))
    employee.health_plan_discount = decimal_value(form.get("health_plan_discount"))
    discount_values = {
        "Outras deduções legais do IRRF": employee.legal_irrf_deductions,
        "Desconto de transporte": employee.transport_discount,
        "Cesta básica": employee.food_basket_discount,
        "Plano de saúde": employee.health_plan_discount,
    }
    invalid_discount = next(
        (label for label, value in discount_values.items() if value < 0), None
    )
    if invalid_discount:
        raise ValueError(f"{invalid_discount} não pode ser negativo.")
    employee.active = bool_from_form(form.get("active"))
    employee.notes = str(form.get("notes", "")).strip() or None


@router.get("")
def list_employees(
    request: Request, q: str = "", status: str = "active", db: Session = Depends(get_db)
):
    stmt = select(Employee)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Employee.name.ilike(pattern),
                Employee.registration_code.ilike(pattern),
                Employee.cpf.ilike(pattern),
                Employee.job_title.ilike(pattern),
            )
        )
    if status == "active":
        stmt = stmt.where(Employee.active.is_(True))
    elif status == "inactive":
        stmt = stmt.where(Employee.active.is_(False))
    employees = db.scalars(stmt.order_by(Employee.name)).all()
    return render(
        request,
        "employees/list.html",
        {"section": "employees", "employees": employees, "q": q, "status": status},
    )


@router.get("/novo")
def new_employee_page(request: Request):
    ensure_role(request, "admin", "operator")
    return render(
        request,
        "employees/form.html",
        {
            "section": "employees",
            "employee": Employee(active=True, monthly_hours=220),
            "mode": "create",
        },
    )


@router.post("/novo")
async def create_employee(request: Request, db: Session = Depends(get_db)):
    ensure_role(request, "admin", "operator")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    employee = Employee()
    try:
        _apply_form(employee, form)
        db.add(employee)
        db.flush()
        add_audit(db, request, "create", "employee", employee.id, name=employee.name)
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = str(exc.orig) if isinstance(exc, IntegrityError) else str(exc)
        flash(request, f"Não foi possível cadastrar: {message}", "error")
        return render(
            request,
            "employees/form.html",
            {
                "section": "employees",
                "employee": employee,
                "mode": "create",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Funcionário cadastrado.", "success")
    return RedirectResponse("/funcionarios", status_code=303)


@router.get("/{employee_id}/editar")
def edit_employee_page(
    employee_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(404)
    return render(
        request,
        "employees/form.html",
        {"section": "employees", "employee": employee, "mode": "edit"},
    )


@router.post("/{employee_id}/editar")
async def edit_employee(
    employee_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin", "operator")
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(404)
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    try:
        _apply_form(employee, form)
        add_audit(db, request, "update", "employee", employee.id, name=employee.name)
        db.commit()
    except (ValueError, IntegrityError) as exc:
        db.rollback()
        message = str(exc.orig) if isinstance(exc, IntegrityError) else str(exc)
        flash(request, f"Não foi possível salvar: {message}", "error")
        return render(
            request,
            "employees/form.html",
            {
                "section": "employees",
                "employee": employee,
                "mode": "edit",
                "form_data": dict(form),
            },
            status_code=422,
        )
    flash(request, "Funcionário atualizado.", "success")
    return RedirectResponse("/funcionarios", status_code=303)


@router.post("/{employee_id}/excluir")
async def delete_employee(
    employee_id: int, request: Request, db: Session = Depends(get_db)
):
    ensure_role(request, "admin")
    form = await request.form()
    validate_csrf(request, form.get("csrf_token"))
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(404)
    name = employee.name
    try:
        db.delete(employee)
        add_audit(db, request, "delete", "employee", employee_id, name=name)
        db.commit()
        flash(request, "Funcionário excluído.", "success")
    except IntegrityError:
        db.rollback()
        flash(
            request,
            "O funcionário possui folhas vinculadas. Inative o cadastro em vez de excluí-lo.",
            "error",
        )
    return RedirectResponse("/funcionarios", status_code=303)
