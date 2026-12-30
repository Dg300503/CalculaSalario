"""Conferência somente leitura das vigências da folha de 2027."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calculations import (
    BusinessRuleError,
    _effective_record,
    validate_inss_brackets,
    validate_irrf_brackets,
    validate_irrf_reduction_brackets,
)
from app.contagem_2027 import totais
from app.database import SessionLocal
from app.models import (
    DsrCalendar,
    InssTable,
    IrrfReductionTable,
    IrrfTable,
    OvertimeRule,
    TaxParameterSet,
)

MINIMO_2027 = Decimal("1743.00")


def conferir(db: Session, competencia: date, pagamento: date) -> list[str]:
    pendencias = []
    dsr = db.scalar(select(DsrCalendar).where(DsrCalendar.competence == competencia))
    if not dsr or dsr.workdays <= 0 or dsr.sundays_holidays < 0:
        pendencias.append("DSR ausente ou inválido")
    elif competencia.year == 2027:
        esperado = totais(competencia.month)
        if (dsr.workdays, dsr.sundays_holidays) != esperado:
            pendencias.append(f"DSR diverge de Contagem (úteis, descansos) {esperado}")

    for modelo, nome, referencia, validar in (
        (OvertimeRule, "Horas extras", competencia, None),
        (InssTable, "INSS", competencia, validate_inss_brackets),
        (IrrfTable, "IRRF", pagamento, validate_irrf_brackets),
        (IrrfReductionTable, "Redução", pagamento, validate_irrf_reduction_brackets),
        (TaxParameterSet, "Deduções", pagamento, None),
    ):
        regra = _effective_record(db, modelo, referencia)
        if regra is None:
            pendencias.append(f"{nome} sem vigência")
            continue
        if regra.valid_from.year < referencia.year:
            pendencias.append(f"{nome} vigente desde {regra.valid_from}, revisar")
        if validar:
            try:
                faixas = validar(regra.brackets)
            except BusinessRuleError as erro:
                pendencias.append(str(erro))
                continue
            if modelo is InssTable and competencia == date(2027, 1, 1):
                if faixas[0].max_value != MINIMO_2027:
                    pendencias.append("INSS de janeiro diverge do mínimo de R$ 1.743")

    return pendencias


def main() -> int:
    revisar = False
    with SessionLocal() as db:
        for mes in range(1, 13):
            inicio = date(2027, mes, 1)
            itens = conferir(db, inicio, inicio)
            revisar |= bool(itens)
            print(inicio, " | ".join(itens) or "Sem alertas automáticos")
    return int(revisar)


if __name__ == "__main__":
    raise SystemExit(main())
