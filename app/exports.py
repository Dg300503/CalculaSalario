from __future__ import annotations

from io import BytesIO
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import Payroll

NAVY = "1F4E78"
LIGHT_BLUE = "DDEBF7"
WHITE = "FFFFFF"
CURRENCY = "R$ #,##0.00;[Red](R$ #,##0.00);-"
HOURS = "0.000;[Red](0.000);-"
PERCENT = "0.00%"
DATE = "dd/mm/yyyy"
COMPETENCE = "mmm/yy"


def _style_header(cell) -> None:
    cell.fill = PatternFill("solid", fgColor=NAVY)
    cell.font = Font(color=WHITE, bold=True)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _autosize(ws, minimum: int = 10, maximum: int = 28) -> None:
    for column in ws.columns:
        letter = get_column_letter(column[0].column)
        width = (
            max((len(str(cell.value or "")) for cell in column), default=minimum) + 2
        )
        ws.column_dimensions[letter].width = min(max(width, minimum), maximum)


def payroll_workbook(payrolls: Iterable[Payroll]) -> bytes:
    rows = list(payrolls)
    wb = Workbook()
    ws = wb.active
    ws.title = "Folha de Pagamentos"
    headers = [
        "Funcionário",
        "Competência",
        "Data pagamento",
        "HR Comum",
        "Minutos Comum",
        "HE COMUM",
        "HR Sábado",
        "Minutos Sábado",
        "HE SÁBADO",
        "HR Domingo",
        "Minutos Domingo",
        "HE DOMINGO",
        "Salário Bruto",
        "Salário Bruto c/ HE",
        "Desconto Transporte",
        "FAIXA IRRF",
        "Parcela deduzida",
        "Desconto IRRF",
        "FAIXA INSS",
        "Desconto INSS",
        "Cesta Básica",
        "Plano de Saúde",
        "Outros Descontos",
        "VALOR HE 60",
        "VALOR HE 65",
        "VALOR HE 85",
        "VALOR HE COMUM",
        "VALOR HE SÁBADO",
        "VALOR HE DOMINGO",
        "TOTAL DSR",
        "TOTAL HE",
        "Salário C/ Desconto INSS",
        "Salário Com Descontos",
        "Adiantamento",
        "Pagamento",
        "Status",
    ]
    ws.append(headers)
    for cell in ws[1]:
        _style_header(cell)
    ws.row_dimensions[1].height = 46
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    for item in rows:
        ws.append(
            [
                item.employee_name_snapshot
                or (item.employee.name if item.employee else ""),
                item.competence,
                item.payment_date,
                item.common_hours,
                item.common_minutes,
                item.common_hours_total,
                item.saturday_hours,
                item.saturday_minutes,
                item.saturday_hours_total,
                item.sunday_hours,
                item.sunday_minutes,
                item.sunday_hours_total,
                item.gross_salary_snapshot,
                item.gross_with_he,
                item.transport_discount_snapshot,
                item.irrf_rate,
                item.irrf_deduction,
                item.irrf_discount,
                item.inss_rate,
                item.inss_discount,
                item.food_basket_discount_snapshot,
                item.health_plan_discount_snapshot,
                item.other_discounts,
                item.he_60_value,
                item.he_65_value,
                item.he_85_value,
                item.common_he_value,
                item.saturday_he_value,
                item.sunday_he_value,
                item.total_dsr,
                item.total_he,
                item.salary_after_inss,
                item.net_before_advance,
                item.advance,
                item.payment_amount,
                "Fechada" if item.status == "closed" else "Rascunho",
            ]
        )

    currency_columns = set(range(13, 36)) - {16, 19}
    hour_columns = {4, 6, 7, 9, 10, 12}
    for row in ws.iter_rows(min_row=2):
        row[1].number_format = COMPETENCE
        row[2].number_format = DATE
        for index in hour_columns:
            row[index - 1].number_format = HOURS
        for index in currency_columns:
            row[index - 1].number_format = CURRENCY
        row[15].number_format = PERCENT
        row[18].number_format = PERCENT

    _autosize(ws)

    dsr = wb.create_sheet("Resumo DSR")
    dsr_headers = [
        "Funcionário",
        "Competência",
        "DSR Comum",
        "DSR Sábado",
        "DSR Domingo",
        "Total DSR",
    ]
    dsr.append(dsr_headers)
    for cell in dsr[1]:
        _style_header(cell)
    for item in rows:
        dsr.append(
            [
                item.employee_name_snapshot
                or (item.employee.name if item.employee else ""),
                item.competence,
                item.dsr_common_value,
                item.dsr_saturday_value,
                item.dsr_sunday_value,
                item.total_dsr,
            ]
        )
    for row in dsr.iter_rows(min_row=2):
        row[1].number_format = COMPETENCE
        for cell in row[2:]:
            cell.number_format = CURRENCY
    _autosize(dsr)

    sources = wb.create_sheet("Referências")
    sources.append(["Fonte", "Endereço"])
    for cell in sources[1]:
        _style_header(cell)
    sources.append(
        [
            "INSS 2026",
            "https://www.gov.br/inss/pt-br/direitos-e-deveres/inscricao-e-contribuicao/tabela-de-contribuicao-mensal",
        ]
    )
    sources.append(
        [
            "IRRF 2026",
            "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026",
        ]
    )
    sources.append(
        [
            "Redução IRRF",
            "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm",
        ]
    )
    sources.column_dimensions["A"].width = 24
    sources.column_dimensions["B"].width = 100

    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def payroll_statement_workbook(item: Payroll) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Espelho da Folha"
    ws.merge_cells("A1:D1")
    ws["A1"] = "Espelho da Folha de Pagamento"
    _style_header(ws["A1"])
    ws["A1"].font = Font(color=WHITE, bold=True, size=15)
    ws.row_dimensions[1].height = 28

    employee_name = item.employee_name_snapshot or (
        item.employee.name if item.employee else ""
    )
    info = [
        ("Funcionário", employee_name, "Competência", item.competence),
        (
            "Data de pagamento",
            item.payment_date,
            "Status",
            "Fechada" if item.status == "closed" else "Rascunho",
        ),
        (
            "Salário-base",
            item.gross_salary_snapshot,
            "Jornada mensal",
            item.monthly_hours_snapshot,
        ),
    ]
    row = 3
    for left_label, left_value, right_label, right_value in info:
        ws.cell(row, 1, left_label).font = Font(bold=True)
        ws.cell(row, 2, left_value)
        ws.cell(row, 3, right_label).font = Font(bold=True)
        ws.cell(row, 4, right_value)
        row += 1
    ws["B4"].number_format = DATE
    ws["D3"].number_format = COMPETENCE
    ws["B5"].number_format = CURRENCY
    ws["D5"].number_format = HOURS

    row += 1
    sections = [
        (
            "Horas extras e DSR",
            [
                ("HE 60%", item.he_60_value),
                ("HE 65%", item.he_65_value),
                ("HE 85%", item.he_85_value),
                ("HE sábado", item.saturday_he_value),
                ("HE domingo", item.sunday_he_value),
                ("DSR comum", item.dsr_common_value),
                ("DSR sábado", item.dsr_saturday_value),
                ("DSR domingo", item.dsr_sunday_value),
                ("Total HE + DSR", item.total_he),
            ],
        ),
        (
            "Proventos e descontos",
            [
                ("Salário bruto com HE", item.gross_with_he),
                ("INSS", item.inss_discount),
                ("IRRF", item.irrf_discount),
                ("Transporte", item.transport_discount_snapshot),
                ("Cesta básica", item.food_basket_discount_snapshot),
                ("Plano de saúde", item.health_plan_discount_snapshot),
                ("Outros descontos", item.other_discounts),
                ("Adiantamento", item.advance),
            ],
        ),
    ]
    for title, values in sections:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        ws.cell(row, 1, title)
        ws.cell(row, 1).fill = PatternFill("solid", fgColor=LIGHT_BLUE)
        ws.cell(row, 1).font = Font(bold=True)
        row += 1
        for label, value in values:
            ws.cell(row, 1, label)
            ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=4)
            ws.cell(row, 2, value)
            ws.cell(row, 2).number_format = CURRENCY
            row += 1
        row += 1

    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    ws.cell(row, 1, "Pagamento líquido")
    ws.cell(row, 1).fill = PatternFill("solid", fgColor=NAVY)
    ws.cell(row, 1).font = Font(color=WHITE, bold=True, size=13)
    ws.cell(row, 4, item.payment_amount)
    ws.cell(row, 4).fill = PatternFill("solid", fgColor=NAVY)
    ws.cell(row, 4).font = Font(color=WHITE, bold=True, size=13)
    ws.cell(row, 4).number_format = CURRENCY

    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 24
    ws.column_dimensions["D"].width = 20
    output = BytesIO()
    wb.save(output)
    return output.getvalue()
