from datetime import date

from app.database import SessionLocal
from app.models import DsrCalendar
from scripts.verificar_2027 import conferir, main


def test_revisa_seed_sem_alterar_dados(clean_database, capsys):
    assert main() == 1
    linhas = capsys.readouterr().out.splitlines()
    assert len(linhas) == 12
    assert "INSS vigente desde 2026" in linhas[0]
    assert "1.743" in linhas[0]
    assert "DSR ausente" in linhas[-1]
    assert main() == 1
    assert capsys.readouterr().out.splitlines() == linhas


def test_pagamento_no_ano_seguinte(clean_database):
    with SessionLocal() as db:
        dezembro = date(2026, 12, 1)
        db.add(DsrCalendar(competence=dezembro, workdays=25, sundays_holidays=6))
        db.flush()
        itens = conferir(db, dezembro, date(2027, 1, 5))
        assert any(item.startswith("IRRF vigente desde 2026") for item in itens)
        prefixos = ("INSS", "DSR", "Horas extras")
        assert not any(item.startswith(prefixos) for item in itens)
        assert not db.dirty
