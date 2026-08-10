from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.calculations import BusinessRuleError, apply_calculation  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import DsrCalendar, Employee, OvertimeRule, Payroll  # noqa: E402
from app.seed import seed_database  # noqa: E402
from app.utils import decimal_value, integer_value, month_start  # noqa: E402


def to_date(value, *, month_only: bool = False) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        result = value.date()
    elif isinstance(value, date):
        result = value
    else:
        text = str(value).strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y-%m", "%m/%Y"):
            try:
                result = datetime.strptime(text, fmt).date()
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"Data inválida: {value}")
    return month_start(result) if month_only else result


def find_employee(session, name: str) -> Employee | None:
    return session.scalars(
        select(Employee).where(func.lower(Employee.name) == name.strip().lower())
    ).first()


def import_employees(session, worksheet) -> tuple[int, int]:
    created = updated = 0
    for row in range(4, 54):
        name = str(worksheet.cell(row, 1).value or "").strip()
        if not name:
            continue
        item = find_employee(session, name)
        if item is None:
            item = Employee(name=name)
            session.add(item)
            created += 1
        else:
            updated += 1
        item.gross_salary = decimal_value(worksheet.cell(row, 2).value)
        item.monthly_hours = decimal_value(worksheet.cell(row, 3).value, Decimal("220"))
        if item.monthly_hours <= 0:
            item.monthly_hours = Decimal("220")
        item.dependents = integer_value(worksheet.cell(row, 4).value)
        item.legal_irrf_deductions = decimal_value(worksheet.cell(row, 5).value)
        item.transport_discount = decimal_value(worksheet.cell(row, 6).value)
        item.food_basket_discount = decimal_value(worksheet.cell(row, 7).value)
        item.health_plan_discount = decimal_value(worksheet.cell(row, 8).value)
        item.active = True
    session.flush()
    return created, updated


def import_dsr(session, worksheet) -> tuple[int, int]:
    created = updated = 0
    for row in range(4, 200):
        competence_value = worksheet.cell(row, 10).value
        if competence_value in (None, ""):
            if row > 30:
                break
            continue
        workdays_raw = worksheet.cell(row, 11).value
        rest_raw = worksheet.cell(row, 12).value
        if workdays_raw in (None, "") and rest_raw in (None, ""):
            continue
        competence = to_date(competence_value, month_only=True)
        item = session.scalars(
            select(DsrCalendar).where(DsrCalendar.competence == competence)
        ).first()
        if item is None:
            item = DsrCalendar(competence=competence)
            session.add(item)
            created += 1
        else:
            updated += 1
        item.workdays = integer_value(workdays_raw)
        item.sundays_holidays = integer_value(rest_raw)
        item.observation = str(worksheet.cell(row, 13).value or "").strip() or None
    session.flush()
    return created, updated


def import_overtime_rule(session, worksheet, reference_year: int) -> str:
    values = {
        str(worksheet.cell(row, 16).value or "").strip(): worksheet.cell(row, 17).value
        for row in range(4, 20)
    }
    required = [
        "Limite HE 60",
        "Limite HE 65",
        "Adicional HE 60",
        "Adicional HE 65",
        "Adicional HE 85",
        "Adicional Sábado",
        "Adicional Domingo",
    ]
    if not all(key in values and values[key] not in (None, "") for key in required):
        return "não encontrada"

    valid_from = date(reference_year, 1, 1)
    rule = session.scalars(
        select(OvertimeRule).where(OvertimeRule.valid_from == valid_from)
    ).first()
    action = "atualizada" if rule else "criada"
    if rule is None:
        rule = OvertimeRule(valid_from=valid_from)
        session.add(rule)
    rule.name = f"Regra de horas extras importada {reference_year}"
    rule.common_tier1_limit = decimal_value(values["Limite HE 60"])
    rule.common_tier2_limit = decimal_value(values["Limite HE 65"])
    rule.common_tier1_rate = decimal_value(values["Adicional HE 60"])
    rule.common_tier2_rate = decimal_value(values["Adicional HE 65"])
    rule.common_tier3_rate = decimal_value(values["Adicional HE 85"])
    rule.saturday_rate = decimal_value(values["Adicional Sábado"])
    rule.sunday_rate = decimal_value(values["Adicional Domingo"])
    rule.active = True
    rule.notes = str(values.get("Regra usada") or "Importada da planilha de origem.")
    session.flush()
    return action


def import_payrolls(
    session, worksheet, *, replace_drafts: bool
) -> tuple[int, int, list[str]]:
    created = updated = 0
    errors: list[str] = []
    for row in range(5, worksheet.max_row + 1):
        name = str(worksheet.cell(row, 1).value or "").strip()
        if name.casefold() == "dsr":
            break
        competence_value = worksheet.cell(row, 2).value
        if not name or competence_value in (None, ""):
            continue
        try:
            employee = find_employee(session, name)
            if employee is None:
                raise ValueError(f"funcionário {name!r} não encontrado")
            if decimal_value(employee.gross_salary) <= 0:
                raise ValueError(f"salário de {name} não informado")
            competence = to_date(competence_value, month_only=True)
            payment_date = to_date(worksheet.cell(row, 3).value)
            if payment_date is None:
                raise ValueError("data de pagamento não informada")

            item = session.scalars(
                select(Payroll).where(
                    Payroll.employee_id == employee.id,
                    Payroll.competence == competence,
                )
            ).first()
            if item is not None and item.status == "closed":
                raise ValueError("a folha existente está fechada")
            if item is not None and not replace_drafts:
                raise ValueError("já existe um rascunho; use --substituir-rascunhos")

            is_new = item is None
            with session.begin_nested():
                if is_new:
                    item = Payroll(
                        employee_id=employee.id, competence=competence, status="draft"
                    )
                    session.add(item)
                item.payment_date = payment_date
                item.common_hours = decimal_value(worksheet.cell(row, 4).value)
                item.common_minutes = integer_value(worksheet.cell(row, 5).value)
                item.saturday_hours = decimal_value(worksheet.cell(row, 7).value)
                item.saturday_minutes = integer_value(worksheet.cell(row, 8).value)
                item.sunday_hours = decimal_value(worksheet.cell(row, 10).value)
                item.sunday_minutes = integer_value(worksheet.cell(row, 11).value)
                item.other_discounts = decimal_value(worksheet.cell(row, 23).value)
                item.advance = decimal_value(worksheet.cell(row, 33).value)
                item.notes = "Importada da planilha de origem."
                session.flush()
                apply_calculation(session, item)
            if is_new:
                created += 1
            else:
                updated += 1
        except (ValueError, BusinessRuleError) as exc:
            errors.append(f"Linha {row} ({name or 'sem nome'}): {exc}")
    session.flush()
    return created, updated, errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Importa cadastros e lançamentos da planilha original."
    )
    parser.add_argument("arquivo", type=Path, help="Caminho do arquivo .xlsx")
    parser.add_argument(
        "--substituir-rascunhos",
        action="store_true",
        help="Atualiza folhas existentes que ainda estejam em rascunho",
    )
    parser.add_argument(
        "--somente-cadastros",
        action="store_true",
        help="Não importa lançamentos da folha",
    )
    parser.add_argument(
        "--simular",
        action="store_true",
        help="Executa todas as validações e desfaz a transação ao final",
    )
    args = parser.parse_args()

    if not args.arquivo.exists():
        parser.error(f"Arquivo não encontrado: {args.arquivo}")

    workbook = load_workbook(args.arquivo, data_only=False)
    if (
        "Tabelas" not in workbook.sheetnames
        or "Folha de Pagamentos" not in workbook.sheetnames
    ):
        parser.error(
            "A planilha deve conter as abas 'Tabelas' e 'Folha de Pagamentos'."
        )

    init_db()
    with SessionLocal() as session:
        seed_database(session)
        tables = workbook["Tabelas"]
        payroll_sheet = workbook["Folha de Pagamentos"]

        employee_counts = import_employees(session, tables)
        dsr_counts = import_dsr(session, tables)
        years = [
            d.year
            for d in (
                to_date(tables.cell(row, 10).value, month_only=True)
                for row in range(4, 30)
                if tables.cell(row, 10).value not in (None, "")
            )
            if d is not None
        ]
        reference_year = min(years) if years else date.today().year
        overtime_action = import_overtime_rule(session, tables, reference_year)

        payroll_counts = (0, 0, [])
        if not args.somente_cadastros:
            payroll_counts = import_payrolls(
                session,
                payroll_sheet,
                replace_drafts=args.substituir_rascunhos,
            )

        if args.simular:
            session.rollback()
        else:
            session.commit()

    print(
        f"Funcionários: {employee_counts[0]} criado(s), {employee_counts[1]} atualizado(s)"
    )
    print(f"Calendários DSR: {dsr_counts[0]} criado(s), {dsr_counts[1]} atualizado(s)")
    print(f"Regra de horas extras: {overtime_action}")
    print(f"Folhas: {payroll_counts[0]} criada(s), {payroll_counts[1]} atualizada(s)")
    if payroll_counts[2]:
        print("Ocorrências:")
        for message in payroll_counts[2]:
            print(f"  - {message}")
    print(
        "Simulação concluída; nenhuma alteração foi gravada."
        if args.simular
        else "Importação concluída."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
