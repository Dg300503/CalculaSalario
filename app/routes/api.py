from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import __version__
from ..database import check_database, engine, get_db
from ..models import Payroll

router = APIRouter(prefix="/api", tags=["API"])


@router.get("/health")
def health(response: Response):
    try:
        check_database()
    except SQLAlchemyError:
        response.status_code = 503
        return {
            "status": "degraded",
            "service": "folha-pagamentos",
            "version": __version__,
            "database": "unavailable",
        }
    return {
        "status": "ok",
        "service": "folha-pagamentos",
        "version": __version__,
        "database": engine.url.get_backend_name(),
    }


@router.get("/payrolls/{payroll_id}")
def payroll_json(payroll_id: int, db: Session = Depends(get_db)):
    item = db.get(Payroll, payroll_id)
    if not item:
        raise HTTPException(404, detail="Folha não encontrada.")
    return {
        "id": item.id,
        "employee_id": item.employee_id,
        "employee": item.employee_name_snapshot,
        "competence": item.competence,
        "payment_date": item.payment_date,
        "status": item.status,
        "hours": {
            "common": item.common_hours_total,
            "saturday": item.saturday_hours_total,
            "sunday": item.sunday_hours_total,
        },
        "overtime": {
            "he_60": item.he_60_value,
            "he_65": item.he_65_value,
            "he_85": item.he_85_value,
            "common": item.common_he_value,
            "saturday": item.saturday_he_value,
            "sunday": item.sunday_he_value,
            "dsr": item.total_dsr,
            "total": item.total_he,
        },
        "taxes": {
            "inss_rate": item.inss_rate,
            "inss": item.inss_discount,
            "irrf_base": item.irrf_base,
            "irrf_rate": item.irrf_rate,
            "irrf_gross": item.irrf_gross,
            "irrf_reduction": item.irrf_reduction,
            "irrf": item.irrf_discount,
        },
        "totals": {
            "gross_salary": item.gross_salary_snapshot,
            "gross_with_he": item.gross_with_he,
            "net_before_advance": item.net_before_advance,
            "advance": item.advance,
            "payment": item.payment_amount,
        },
        "references": {
            "overtime_rule_id": item.overtime_rule_id,
            "dsr_calendar_id": item.dsr_calendar_id,
            "inss_table_id": item.inss_table_id,
            "irrf_table_id": item.irrf_table_id,
            "irrf_reduction_table_id": item.irrf_reduction_table_id,
            "tax_parameter_set_id": item.tax_parameter_set_id,
        },
        "calculated_at": item.calculated_at,
        "calculation_version": item.calculation_version,
    }
