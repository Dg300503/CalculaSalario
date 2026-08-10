from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import DsrCalendar, Employee, Payroll
from ..utils import month_start
from ..web import render

router = APIRouter()


@router.get("/")
def dashboard(request: Request, db: Session = Depends(get_db)):
    latest_competence = db.scalar(select(func.max(Payroll.competence)))
    reference_competence = latest_competence or month_start(date.today())
    employee_count = (
        db.scalar(
            select(func.count()).select_from(Employee).where(Employee.active.is_(True))
        )
        or 0
    )
    payroll_count = (
        db.scalar(
            select(func.count())
            .select_from(Payroll)
            .where(Payroll.competence == reference_competence)
        )
        or 0
    )
    payment_total = db.scalar(
        select(func.coalesce(func.sum(Payroll.payment_amount), 0)).where(
            Payroll.competence == reference_competence
        )
    ) or Decimal("0")
    closed_count = (
        db.scalar(
            select(func.count())
            .select_from(Payroll)
            .where(
                Payroll.competence == reference_competence,
                Payroll.status == "closed",
            )
        )
        or 0
    )
    latest_payrolls = db.scalars(
        select(Payroll)
        .options(joinedload(Payroll.employee))
        .order_by(desc(Payroll.updated_at), desc(Payroll.id))
        .limit(8)
    ).all()
    dsr = db.scalars(
        select(DsrCalendar).where(DsrCalendar.competence == reference_competence)
    ).first()
    return render(
        request,
        "dashboard.html",
        {
            "section": "dashboard",
            "reference_competence": reference_competence,
            "employee_count": employee_count,
            "payroll_count": payroll_count,
            "payment_total": payment_total,
            "closed_count": closed_count,
            "latest_payrolls": latest_payrolls,
            "dsr": dsr,
        },
    )
