from datetime import date

from app.database import SessionLocal
from app.models import AppSetting, DsrCalendar
from app.seed import seed_database
from scripts.verificar_2027 import conferir, main


def test_revisa_seed_sem_alterar_dados(clean_database, capsys):
    assert main() == 1
    linhas = capsys.readouterr().out.splitlines()
    assert len(linhas) == 12
    assert "INSS vigente desde 2026" in linhas[0]
    assert "1.743" in linhas[0]
    assert all("DSR" not in linha for linha in linhas)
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


def test_contagem_2027_preserva_cadastros(clean_database):
    with SessionLocal() as db:
        meses = [
            db.query(DsrCalendar).filter_by(competence=date(2027, mes, 1)).one()
            for mes in range(1, 13)
        ]
        uteis = [25, 24, 25, 25, 24, 26, 27, 26, 25, 25, 23, 26]
        descansos = [6, 4, 6, 5, 7, 4, 4, 5, 5, 6, 7, 5]
        assert [m.workdays for m in meses] == uteis
        assert [m.sundays_holidays for m in meses] == descansos
        db.delete(db.get(AppSetting, "dsr_contagem_2027"))
        db.delete(meses[-1])
        meses[0].workdays = 20
        db.commit()
        seed_database(db)
        seed_database(db)
        db.expire_all()
        inicio = date(2027, 1, 1)
        assert meses[0].workdays == 20
        assert any("DSR diverge" in x for x in conferir(db, inicio, inicio))
        dezembro = date(2027, 12, 1)
        assert db.query(DsrCalendar).filter_by(competence=dezembro).one().workdays == 26
