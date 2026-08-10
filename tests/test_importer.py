from __future__ import annotations

from datetime import date

from openpyxl import Workbook

from app.database import SessionLocal
from scripts.importar_planilha import (
    import_dsr,
    import_employees,
    import_overtime_rule,
    import_payrolls,
)


def synthetic_workbook():
    workbook = Workbook()
    payroll = workbook.active
    payroll.title = "Folha de Pagamentos"
    tables = workbook.create_sheet("Tabelas")

    employees = [
        ("Funcionário sem salário", 0, 220, 0, 0, 0, 5, 30),
        ("Funcionário demonstração", 5000, 220, 0, 0, 0, 5, 30),
    ]
    for row, values in enumerate(employees, start=4):
        for column, value in enumerate(values, start=1):
            tables.cell(row, column, value)

    tables.cell(4, 10, date(2026, 1, 1))
    tables.cell(4, 11, 19)
    tables.cell(4, 12, 6)

    overtime = [
        ("Limite HE 60", 20),
        ("Limite HE 65", 20),
        ("Adicional HE 60", 0.60),
        ("Adicional HE 65", 0.65),
        ("Adicional HE 85", 0.85),
        ("Adicional Sábado", 0.75),
        ("Adicional Domingo", 1.00),
        ("Regra usada", "Fixture sintética"),
    ]
    for row, (label, value) in enumerate(overtime, start=4):
        tables.cell(row, 16, label)
        tables.cell(row, 17, value)

    rows = [
        (
            5,
            "Funcionário sem salário",
            date(2026, 1, 1),
            date(2026, 2, 5),
            16,
            0,
            11.5,
            0,
            9.5,
            0,
            181.16,
            0,
        ),
        (
            6,
            "Funcionário demonstração",
            date(2026, 1, 1),
            date(2026, 2, 5),
            43.266,
            0,
            18.53,
            0,
            44.5,
            0,
            0,
            2000,
        ),
    ]
    for (
        row,
        name,
        competence,
        payment_date,
        common,
        common_minutes,
        saturday,
        saturday_minutes,
        sunday,
        sunday_minutes,
        other,
        advance,
    ) in rows:
        payroll.cell(row, 1, name)
        payroll.cell(row, 2, competence)
        payroll.cell(row, 3, payment_date)
        payroll.cell(row, 4, common)
        payroll.cell(row, 5, common_minutes)
        payroll.cell(row, 7, saturday)
        payroll.cell(row, 8, saturday_minutes)
        payroll.cell(row, 10, sunday)
        payroll.cell(row, 11, sunday_minutes)
        payroll.cell(row, 23, other)
        payroll.cell(row, 33, advance)
    payroll.cell(7, 1, "DSR")
    return workbook


def test_workbook_import_stops_before_support_tables(clean_database):
    workbook = synthetic_workbook()
    with SessionLocal() as db:
        tables = workbook["Tabelas"]
        sheet = workbook["Folha de Pagamentos"]
        assert import_employees(db, tables) == (0, 2)
        assert import_dsr(db, tables) == (0, 1)
        assert import_overtime_rule(db, tables, 2026) == "atualizada"
        created, updated, errors = import_payrolls(db, sheet, replace_drafts=True)
        db.rollback()

    assert created == 0
    assert updated == 1
    assert errors == [
        "Linha 5 (Funcionário sem salário): salário de Funcionário sem salário não informado"
    ]
