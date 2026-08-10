from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Payroll


LOCK_MESSAGE = (
    "Este cadastro foi utilizado por uma folha fechada e não pode ser alterado. "
    "Crie uma nova versão com outra vigência para preservar o histórico."
)


def is_used_by_closed_payroll(
    session: Session, payroll_field: str, entity_id: int
) -> bool:
    column = getattr(Payroll, payroll_field, None)
    if column is None:
        raise ValueError(f"Campo de vínculo inválido: {payroll_field}")
    count = (
        session.scalar(
            select(func.count())
            .select_from(Payroll)
            .where(
                Payroll.status == "closed",
                column == entity_id,
            )
        )
        or 0
    )
    return count > 0


def assert_not_used_by_closed_payroll(
    session: Session, payroll_field: str, entity_id: int
) -> None:
    if is_used_by_closed_payroll(session, payroll_field, entity_id):
        raise ValueError(LOCK_MESSAGE)
