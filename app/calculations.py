from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from .models import (
    DsrCalendar,
    Employee,
    InssBracket,
    InssTable,
    IrrfBracket,
    IrrfReductionBracket,
    IrrfReductionTable,
    IrrfTable,
    OvertimeRule,
    Payroll,
    TaxParameterSet,
)
from .utils import decimal_value, month_start

CENT = Decimal("0.01")
THOUSANDTH = Decimal("0.001")
SIX_DECIMALS = Decimal("0.000001")
ZERO = Decimal("0")
ONE = Decimal("1")


class BusinessRuleError(ValueError):
    pass


def money(value: Any) -> Decimal:
    return decimal_value(value).quantize(CENT, rounding=ROUND_HALF_UP)


def display_hours(value: Any) -> Decimal:
    return decimal_value(value).quantize(THOUSANDTH, rounding=ROUND_HALF_UP)


def precise_value(value: Any) -> Decimal:
    return decimal_value(value).quantize(SIX_DECIMALS, rounding=ROUND_HALF_UP)


def _effective_record(
    session: Session, model, reference_date: date, *, load_brackets: bool = False
):
    stmt = select(model).where(
        model.active.is_(True),
        model.valid_from <= reference_date,
        or_(model.valid_to.is_(None), model.valid_to >= reference_date),
    )
    if load_brackets:
        stmt = stmt.options(selectinload(model.brackets))
    stmt = stmt.order_by(model.valid_from.desc())
    return session.scalars(stmt).first()


def _hours(hours: Any, minutes: int) -> Decimal:
    return decimal_value(hours) + (Decimal(minutes or 0) / Decimal("60"))


def validate_inss_brackets(brackets: Iterable[InssBracket]) -> list[InssBracket]:
    ordered = sorted(
        list(brackets), key=lambda item: (item.position, decimal_value(item.max_value))
    )
    if not ordered:
        raise BusinessRuleError("A tabela do INSS não possui faixas cadastradas.")

    previous_max = ZERO
    cumulative_raw = ZERO
    for index, bracket in enumerate(ordered):
        minimum = decimal_value(bracket.min_value)
        maximum = decimal_value(bracket.max_value)
        rate = decimal_value(bracket.rate)
        contribution_at_ceiling = decimal_value(bracket.max_contribution)
        expected_minimum = ZERO if index == 0 else previous_max + CENT
        if minimum != expected_minimum:
            raise BusinessRuleError(
                "As faixas do INSS devem ser contínuas; "
                f"a posição {bracket.position} deveria iniciar em {expected_minimum:.2f}."
            )
        if maximum <= previous_max or rate < ZERO or contribution_at_ceiling < ZERO:
            raise BusinessRuleError(
                f"A faixa {bracket.position} do INSS possui valores inválidos."
            )
        cumulative_raw += (maximum - previous_max) * rate
        expected_contribution = money(cumulative_raw)
        if money(contribution_at_ceiling) != expected_contribution:
            raise BusinessRuleError(
                f"O valor acumulado da faixa {bracket.position} do INSS deveria ser "
                f"{expected_contribution:.2f}."
            )
        previous_max = maximum
    return ordered


def validate_irrf_brackets(brackets: Iterable[IrrfBracket]) -> list[IrrfBracket]:
    ordered = sorted(
        list(brackets), key=lambda item: (item.position, decimal_value(item.min_value))
    )
    if not ordered:
        raise BusinessRuleError("A tabela do IRRF não possui faixas cadastradas.")

    previous_max: Decimal | None = None
    for index, bracket in enumerate(ordered):
        minimum = decimal_value(bracket.min_value)
        maximum = (
            decimal_value(bracket.max_value) if bracket.max_value is not None else None
        )
        rate = decimal_value(bracket.rate)
        deduction = decimal_value(bracket.deduction)
        expected_minimum = ZERO if index == 0 else decimal_value(previous_max) + CENT
        if minimum != expected_minimum:
            raise BusinessRuleError(
                "As faixas do IRRF devem ser contínuas; "
                f"a posição {bracket.position} deveria iniciar em {expected_minimum:.2f}."
            )
        if rate < ZERO or deduction < ZERO:
            raise BusinessRuleError(
                f"A faixa {bracket.position} do IRRF possui valores negativos."
            )
        if maximum is None:
            if index != len(ordered) - 1:
                raise BusinessRuleError(
                    "Somente a última faixa do IRRF pode ficar sem valor máximo."
                )
        elif maximum < minimum:
            raise BusinessRuleError(
                f"A faixa {bracket.position} do IRRF possui limites inválidos."
            )
        elif index == len(ordered) - 1:
            raise BusinessRuleError(
                "A última faixa do IRRF deve ficar sem valor máximo."
            )
        previous_max = maximum
    return ordered


def validate_irrf_reduction_brackets(
    brackets: Iterable[IrrfReductionBracket],
) -> list[IrrfReductionBracket]:
    ordered = sorted(
        list(brackets), key=lambda item: (item.position, decimal_value(item.min_income))
    )
    if not ordered:
        raise BusinessRuleError(
            "A tabela de redução do IRRF não possui faixas cadastradas."
        )

    previous_max: Decimal | None = None
    for index, bracket in enumerate(ordered):
        minimum = decimal_value(bracket.min_income)
        maximum = decimal_value(bracket.max_income)
        expected_minimum = ZERO if index == 0 else decimal_value(previous_max) + CENT
        if minimum != expected_minimum:
            raise BusinessRuleError(
                "As faixas de redução do IRRF devem ser contínuas; "
                f"a posição {bracket.position} deveria iniciar em {expected_minimum:.2f}."
            )
        if maximum < minimum:
            raise BusinessRuleError(
                f"A faixa {bracket.position} da redução do IRRF possui limites inválidos."
            )
        has_flat = bracket.flat_cap is not None
        has_constant = bracket.formula_constant is not None
        has_factor = bracket.formula_factor is not None
        if has_flat == (has_constant or has_factor):
            raise BusinessRuleError(
                f"A faixa {bracket.position} da redução do IRRF deve usar limite fixo ou fórmula, não ambos."
            )
        if has_constant != has_factor:
            raise BusinessRuleError(
                f"A faixa {bracket.position} da redução do IRRF exige constante e fator da fórmula."
            )
        values = [bracket.flat_cap, bracket.formula_constant, bracket.formula_factor]
        if any(value is not None and decimal_value(value) < ZERO for value in values):
            raise BusinessRuleError(
                f"A faixa {bracket.position} da redução do IRRF possui valores negativos."
            )
        previous_max = maximum
    return ordered


def calculate_inss(
    base: Decimal, brackets: Iterable[InssBracket]
) -> tuple[Decimal, Decimal]:
    ordered = validate_inss_brackets(brackets)
    if base <= ZERO:
        return ZERO, ZERO

    previous_max = ZERO
    previous_cumulative = ZERO
    for bracket in ordered:
        max_value = decimal_value(bracket.max_value)
        rate = decimal_value(bracket.rate)
        if base <= max_value:
            contribution = previous_cumulative + (base - previous_max) * rate
            return money(max(ZERO, contribution)), rate
        previous_max = max_value
        previous_cumulative = decimal_value(bracket.max_contribution)

    last = ordered[-1]
    return money(last.max_contribution), decimal_value(last.rate)


def calculate_irrf_bracket(
    base: Decimal, brackets: Iterable[IrrfBracket]
) -> tuple[Decimal, Decimal, Decimal]:
    ordered = validate_irrf_brackets(brackets)

    selected: IrrfBracket | None = None
    for bracket in ordered:
        minimum = decimal_value(bracket.min_value)
        maximum = (
            decimal_value(bracket.max_value) if bracket.max_value is not None else None
        )
        if base >= minimum and (maximum is None or base <= maximum):
            selected = bracket
            break
    if selected is None:
        selected = ordered[-1]

    rate = decimal_value(selected.rate)
    deduction = decimal_value(selected.deduction)
    gross_tax = money(max(ZERO, base * rate - deduction))
    return gross_tax, rate, deduction


def calculate_irrf_reduction(
    taxable_income: Decimal,
    gross_irrf: Decimal,
    brackets: Iterable[IrrfReductionBracket],
) -> Decimal:
    ordered = validate_irrf_reduction_brackets(brackets)
    if gross_irrf <= ZERO:
        return ZERO
    for bracket in ordered:
        minimum = decimal_value(bracket.min_income)
        maximum = decimal_value(bracket.max_income)
        if minimum <= taxable_income <= maximum:
            if bracket.flat_cap is not None:
                reduction = decimal_value(bracket.flat_cap)
            else:
                constant = decimal_value(bracket.formula_constant)
                factor = decimal_value(bracket.formula_factor)
                reduction = max(ZERO, constant - factor * taxable_income)
            return precise_value(min(gross_irrf, reduction))
    return ZERO


def calculate_from_models(
    payroll: Payroll,
    employee: Employee,
    overtime_rule: OvertimeRule,
    dsr_calendar: DsrCalendar,
    inss_table: InssTable,
    irrf_table: IrrfTable,
    reduction_table: IrrfReductionTable | None,
    tax_parameters: TaxParameterSet,
) -> dict[str, Decimal | int | str]:
    salary = decimal_value(employee.gross_salary)
    monthly_hours = decimal_value(employee.monthly_hours)
    if salary <= ZERO:
        raise BusinessRuleError(
            f"O salário bruto de {employee.name} deve ser maior que zero."
        )
    if monthly_hours <= ZERO:
        raise BusinessRuleError(
            f"A jornada mensal de {employee.name} deve ser maior que zero."
        )
    for label, value in [
        ("Horas comuns", payroll.common_hours),
        ("Horas de sábado", payroll.saturday_hours),
        ("Horas de domingo", payroll.sunday_hours),
        ("Outros descontos", payroll.other_discounts),
        ("Adiantamento", payroll.advance),
    ]:
        if decimal_value(value) < ZERO:
            raise BusinessRuleError(f"{label} não pode ser negativo.")
    for label, minutes in [
        ("Minutos comuns", payroll.common_minutes),
        ("Minutos de sábado", payroll.saturday_minutes),
        ("Minutos de domingo", payroll.sunday_minutes),
    ]:
        normalized_minutes = int(minutes or 0)
        if normalized_minutes < 0 or normalized_minutes > 59:
            raise BusinessRuleError(f"{label} deve estar entre 0 e 59.")

    common_hours_raw = _hours(payroll.common_hours, payroll.common_minutes)
    saturday_hours_raw = _hours(payroll.saturday_hours, payroll.saturday_minutes)
    sunday_hours_raw = _hours(payroll.sunday_hours, payroll.sunday_minutes)

    hourly_rate_raw = salary / monthly_hours
    limit_60 = decimal_value(overtime_rule.common_tier1_limit)
    limit_65 = decimal_value(overtime_rule.common_tier2_limit)
    if limit_60 < ZERO or limit_65 < ZERO:
        raise BusinessRuleError(
            "Os limites das faixas de horas extras não podem ser negativos."
        )

    hours_60 = min(common_hours_raw, limit_60)
    hours_65 = min(max(common_hours_raw - limit_60, ZERO), limit_65)
    hours_85 = max(common_hours_raw - limit_60 - limit_65, ZERO)

    he_60 = money(
        hours_60
        * hourly_rate_raw
        * (ONE + decimal_value(overtime_rule.common_tier1_rate))
    )
    he_65 = money(
        hours_65
        * hourly_rate_raw
        * (ONE + decimal_value(overtime_rule.common_tier2_rate))
    )
    he_85 = money(
        hours_85
        * hourly_rate_raw
        * (ONE + decimal_value(overtime_rule.common_tier3_rate))
    )
    common_he = money(he_60 + he_65 + he_85)
    saturday_he = money(
        saturday_hours_raw
        * hourly_rate_raw
        * (ONE + decimal_value(overtime_rule.saturday_rate))
    )
    sunday_he = money(
        sunday_hours_raw
        * hourly_rate_raw
        * (ONE + decimal_value(overtime_rule.sunday_rate))
    )

    if dsr_calendar.workdays > 0:
        workdays = Decimal(dsr_calendar.workdays)
        rest_days = Decimal(dsr_calendar.sundays_holidays)
        dsr_common = money(common_he / workdays * rest_days)
        dsr_saturday = money(saturday_he / workdays * rest_days)
        dsr_sunday = money(sunday_he / workdays * rest_days)
    else:
        dsr_common = dsr_saturday = dsr_sunday = ZERO

    total_dsr = money(dsr_common + dsr_saturday + dsr_sunday)
    total_he = money(common_he + saturday_he + sunday_he + total_dsr)
    gross_with_he = money(salary + total_he)

    inss_discount, inss_rate = calculate_inss(gross_with_he, inss_table.brackets)

    dependent_deduction = decimal_value(tax_parameters.dependent_deduction)
    legal_deductions_total = money(
        inss_discount
        + Decimal(employee.dependents or 0) * dependent_deduction
        + decimal_value(employee.legal_irrf_deductions)
    )
    simplified = decimal_value(tax_parameters.simplified_discount_limit)
    deduction_used = money(max(legal_deductions_total, simplified))
    irrf_base = money(max(ZERO, gross_with_he - deduction_used))
    irrf_gross, irrf_rate, irrf_deduction = calculate_irrf_bracket(
        irrf_base, irrf_table.brackets
    )
    irrf_reduction = (
        calculate_irrf_reduction(gross_with_he, irrf_gross, reduction_table.brackets)
        if reduction_table
        else ZERO
    )
    irrf_discount = money(max(ZERO, irrf_gross - irrf_reduction))

    transport = decimal_value(
        payroll.transport_discount_override
        if payroll.transport_discount_override is not None
        else employee.transport_discount
    )
    food_basket = decimal_value(
        payroll.food_basket_discount_override
        if payroll.food_basket_discount_override is not None
        else employee.food_basket_discount
    )
    health_plan = decimal_value(
        payroll.health_plan_discount_override
        if payroll.health_plan_discount_override is not None
        else employee.health_plan_discount
    )
    other_discounts = decimal_value(payroll.other_discounts)
    advance = decimal_value(payroll.advance)
    deduction_values = {
        "Desconto de transporte": transport,
        "Cesta básica": food_basket,
        "Plano de saúde": health_plan,
        "Outros descontos": other_discounts,
        "Adiantamento": advance,
    }
    invalid_deduction = next(
        (label for label, value in deduction_values.items() if value < ZERO), None
    )
    if invalid_deduction:
        raise BusinessRuleError(f"{invalid_deduction} não pode ser negativo.")

    salary_after_inss = money(gross_with_he - inss_discount)
    net_before_advance = money(
        gross_with_he
        - transport
        - irrf_discount
        - inss_discount
        - food_basket
        - health_plan
        - other_discounts
    )
    payment_amount = money(net_before_advance - advance)

    return {
        "employee_name_snapshot": employee.name,
        "gross_salary_snapshot": money(salary),
        "monthly_hours_snapshot": display_hours(monthly_hours),
        "dependents_snapshot": int(employee.dependents or 0),
        "legal_irrf_deductions_snapshot": money(employee.legal_irrf_deductions),
        "transport_discount_snapshot": money(transport),
        "food_basket_discount_snapshot": money(food_basket),
        "health_plan_discount_snapshot": money(health_plan),
        "common_hours_total": display_hours(common_hours_raw),
        "saturday_hours_total": display_hours(saturday_hours_raw),
        "sunday_hours_total": display_hours(sunday_hours_raw),
        "hourly_rate": precise_value(hourly_rate_raw),
        "he_60_value": he_60,
        "he_65_value": he_65,
        "he_85_value": he_85,
        "common_he_value": common_he,
        "saturday_he_value": saturday_he,
        "sunday_he_value": sunday_he,
        "dsr_common_value": dsr_common,
        "dsr_saturday_value": dsr_saturday,
        "dsr_sunday_value": dsr_sunday,
        "total_dsr": total_dsr,
        "total_he": total_he,
        "gross_with_he": gross_with_he,
        "inss_rate": inss_rate,
        "inss_discount": inss_discount,
        "legal_deductions_total": legal_deductions_total,
        "deduction_used_irrf": deduction_used,
        "irrf_base": irrf_base,
        "irrf_rate": irrf_rate,
        "irrf_deduction": money(irrf_deduction),
        "irrf_gross": irrf_gross,
        "irrf_reduction": irrf_reduction,
        "irrf_discount": irrf_discount,
        "salary_after_inss": salary_after_inss,
        "net_before_advance": net_before_advance,
        "payment_amount": payment_amount,
    }


def apply_calculation(
    session: Session, payroll: Payroll, *, allow_closed: bool = False
) -> Payroll:
    if payroll.status == "closed" and not allow_closed:
        raise BusinessRuleError("A folha está fechada. Reabra-a antes de recalcular.")

    payroll.competence = month_start(payroll.competence)
    employee = session.get(Employee, payroll.employee_id)
    if employee is None:
        raise BusinessRuleError("Funcionário não encontrado.")

    overtime_rule = _effective_record(session, OvertimeRule, payroll.competence)
    dsr_calendar = session.scalars(
        select(DsrCalendar).where(DsrCalendar.competence == payroll.competence)
    ).first()
    inss_table = _effective_record(
        session, InssTable, payroll.competence, load_brackets=True
    )
    irrf_table = _effective_record(
        session, IrrfTable, payroll.payment_date, load_brackets=True
    )
    reduction_table = _effective_record(
        session, IrrfReductionTable, payroll.payment_date, load_brackets=True
    )
    tax_parameters = _effective_record(session, TaxParameterSet, payroll.payment_date)

    missing: list[str] = []
    if overtime_rule is None:
        missing.append("regra de horas extras")
    if dsr_calendar is None:
        missing.append("calendário DSR da competência")
    if inss_table is None:
        missing.append("tabela INSS vigente")
    if irrf_table is None:
        missing.append("tabela IRRF vigente")
    if tax_parameters is None:
        missing.append("parâmetros IRRF vigentes")
    if missing:
        raise BusinessRuleError("Cadastros ausentes: " + ", ".join(missing) + ".")

    result = calculate_from_models(
        payroll,
        employee,
        overtime_rule,
        dsr_calendar,
        inss_table,
        irrf_table,
        reduction_table,
        tax_parameters,
    )
    for field, value in result.items():
        setattr(payroll, field, value)

    payroll.overtime_rule_id = overtime_rule.id
    payroll.dsr_calendar_id = dsr_calendar.id
    payroll.inss_table_id = inss_table.id
    payroll.irrf_table_id = irrf_table.id
    payroll.irrf_reduction_table_id = reduction_table.id if reduction_table else None
    payroll.tax_parameter_set_id = tax_parameters.id
    payroll.calculated_at = datetime.now(timezone.utc)
    payroll.calculation_version = "1.0"
    payroll.calculation_details = json.dumps(
        {
            "employee": employee.name,
            "competence": payroll.competence.isoformat(),
            "payment_date": payroll.payment_date.isoformat(),
            "reference_ids": {
                "overtime_rule": overtime_rule.id,
                "dsr_calendar": dsr_calendar.id,
                "inss_table": inss_table.id,
                "irrf_table": irrf_table.id,
                "irrf_reduction_table": reduction_table.id if reduction_table else None,
                "tax_parameter_set": tax_parameters.id,
            },
            "result": {key: str(value) for key, value in result.items()},
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return payroll
