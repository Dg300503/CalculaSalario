from __future__ import annotations

from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..exports import payroll_statement_workbook, payroll_workbook
from ..models import Payroll
from ..utils import parse_month

router = APIRouter(prefix="/relatorios", tags=["Relatórios"])


@router.get("/folha.xlsx")
def export_payrolls(
    request: Request, competence: str | None = None, db: Session = Depends(get_db)
):
    stmt = (
        select(Payroll)
        .options(joinedload(Payroll.employee))
        .order_by(Payroll.competence, Payroll.id)
    )
    filename = "folha_pagamentos.xlsx"
    if competence:
        try:
            competence_date = parse_month(competence, required=True)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        stmt = stmt.where(Payroll.competence == competence_date)
        filename = f"folha_pagamentos_{competence_date.strftime('%Y_%m')}.xlsx"
    rows = db.scalars(stmt).unique().all()
    content = payroll_workbook(rows)
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/folha/{payroll_id}/espelho.xlsx")
def export_statement(payroll_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.scalar(
        select(Payroll)
        .options(joinedload(Payroll.employee))
        .where(Payroll.id == payroll_id)
    )
    if item is None:
        raise HTTPException(404)
    content = payroll_statement_workbook(item)
    filename = f"espelho_folha_{item.id}_{item.competence.strftime('%Y_%m')}.xlsx"
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
