"""Calendário Centrasa/FIEMG 2027 para Contagem (MG)."""

from calendar import monthrange
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import DsrCalendar

NACIONAIS = {
    (1, 1),
    (4, 21),
    (5, 1),
    (9, 7),
    (10, 12),
    (11, 2),
    (11, 15),
    (11, 20),
    (12, 25),
}
CONTAGEM = {(3, 19), (3, 26), (5, 27)}


def totais(mes: int) -> tuple[int, int]:
    dias = monthrange(2027, mes)[1]
    descansos = sum(
        date(2027, mes, dia).weekday() == 6 or (mes, dia) in NACIONAIS | CONTAGEM
        for dia in range(1, dias + 1)
    )
    return dias - descansos, descansos


def cadastrar_calendario(session: Session) -> None:
    existentes = set(
        session.scalars(
            select(DsrCalendar.competence).where(
                DsrCalendar.competence.between(date(2027, 1, 1), date(2027, 12, 1))
            )
        )
    )
    for mes in range(1, 13):
        inicio = date(2027, mes, 1)
        if inicio in existentes:
            continue
        uteis, descansos = totais(mes)
        session.add(
            DsrCalendar(
                competence=inicio,
                workdays=uteis,
                sundays_holidays=descansos,
                observation="Centrasa/FIEMG 2027 • Contagem/MG • Segunda a sábado",
            )
        )
