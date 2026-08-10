from datetime import date
from decimal import Decimal

import pytest

from app.calculations import (
    BusinessRuleError,
    calculate_from_models,
    calculate_inss,
    calculate_irrf_bracket,
)
from app.models import (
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


def context():
    employee = Employee(
        name="Funcionário Teste",
        gross_salary=Decimal("5000"),
        monthly_hours=Decimal("220"),
        dependents=0,
        legal_irrf_deductions=0,
        transport_discount=0,
        food_basket_discount=5,
        health_plan_discount=30,
    )
    rule = OvertimeRule(
        name="Modelo",
        valid_from=date(2026, 1, 1),
        common_tier1_limit=20,
        common_tier2_limit=20,
        common_tier1_rate=Decimal("0.60"),
        common_tier2_rate=Decimal("0.65"),
        common_tier3_rate=Decimal("0.85"),
        saturday_rate=Decimal("0.75"),
        sunday_rate=Decimal("1.00"),
    )
    dsr = DsrCalendar(competence=date(2026, 1, 1), workdays=19, sundays_holidays=6)
    inss = InssTable(
        name="INSS 2026",
        valid_from=date(2026, 1, 1),
        brackets=[
            InssBracket(
                position=1,
                min_value=0,
                max_value=Decimal("1621.00"),
                rate=Decimal("0.075"),
                max_contribution=Decimal("121.58"),
            ),
            InssBracket(
                position=2,
                min_value=Decimal("1621.01"),
                max_value=Decimal("2902.84"),
                rate=Decimal("0.09"),
                max_contribution=Decimal("236.94"),
            ),
            InssBracket(
                position=3,
                min_value=Decimal("2902.85"),
                max_value=Decimal("4354.27"),
                rate=Decimal("0.12"),
                max_contribution=Decimal("411.11"),
            ),
            InssBracket(
                position=4,
                min_value=Decimal("4354.28"),
                max_value=Decimal("8475.55"),
                rate=Decimal("0.14"),
                max_contribution=Decimal("988.09"),
            ),
        ],
    )
    irrf = IrrfTable(
        name="IRRF 2026",
        valid_from=date(2026, 1, 1),
        brackets=[
            IrrfBracket(
                position=1,
                min_value=0,
                max_value=Decimal("2428.80"),
                rate=0,
                deduction=0,
            ),
            IrrfBracket(
                position=2,
                min_value=Decimal("2428.81"),
                max_value=Decimal("2826.65"),
                rate=Decimal("0.075"),
                deduction=Decimal("182.16"),
            ),
            IrrfBracket(
                position=3,
                min_value=Decimal("2826.66"),
                max_value=Decimal("3751.05"),
                rate=Decimal("0.15"),
                deduction=Decimal("394.16"),
            ),
            IrrfBracket(
                position=4,
                min_value=Decimal("3751.06"),
                max_value=Decimal("4664.68"),
                rate=Decimal("0.225"),
                deduction=Decimal("675.49"),
            ),
            IrrfBracket(
                position=5,
                min_value=Decimal("4664.69"),
                max_value=None,
                rate=Decimal("0.275"),
                deduction=Decimal("908.73"),
            ),
        ],
    )
    reduction = IrrfReductionTable(
        name="Redução 2026",
        valid_from=date(2026, 1, 1),
        brackets=[
            IrrfReductionBracket(
                position=1,
                min_income=0,
                max_income=Decimal("5000"),
                flat_cap=Decimal("312.89"),
            ),
            IrrfReductionBracket(
                position=2,
                min_income=Decimal("5000.01"),
                max_income=Decimal("7350"),
                formula_constant=Decimal("978.62"),
                formula_factor=Decimal("0.133145"),
            ),
        ],
    )
    params = TaxParameterSet(
        name="Parâmetros 2026",
        valid_from=date(2026, 1, 1),
        dependent_deduction=Decimal("189.59"),
        simplified_discount_limit=Decimal("607.20"),
    )
    return employee, rule, dsr, inss, irrf, reduction, params


def test_daniel_matches_spreadsheet_model():
    employee, rule, dsr, inss, irrf, reduction, params = context()
    payroll = Payroll(
        employee_id=1,
        competence=date(2026, 1, 1),
        payment_date=date(2026, 2, 5),
        common_hours=Decimal("43.266"),
        common_minutes=0,
        saturday_hours=Decimal("18.53"),
        saturday_minutes=0,
        sunday_hours=Decimal("44.5"),
        sunday_minutes=0,
        other_discounts=0,
        advance=2000,
    )
    result = calculate_from_models(
        payroll, employee, rule, dsr, inss, irrf, reduction, params
    )
    expected = {
        "he_60_value": "727.27",
        "he_65_value": "750.00",
        "he_85_value": "137.32",
        "common_he_value": "1614.59",
        "saturday_he_value": "736.99",
        "sunday_he_value": "2022.73",
        "dsr_common_value": "509.87",
        "dsr_saturday_value": "232.73",
        "dsr_sunday_value": "638.76",
        "total_he": "5755.67",
        "gross_with_he": "10755.67",
        "inss_discount": "988.09",
        "irrf_discount": "1777.35",
        "net_before_advance": "7955.23",
        "payment_amount": "5955.23",
    }
    for field, value in expected.items():
        assert result[field] == Decimal(value), field


def test_inss_is_capped_at_last_bracket():
    _, _, _, inss, _, _, _ = context()
    value, rate = calculate_inss(Decimal("50000"), inss.brackets)
    assert value == Decimal("988.09")
    assert rate == Decimal("0.14")


def test_dsr_is_zero_when_workdays_are_zero():
    employee, rule, dsr, inss, irrf, reduction, params = context()
    dsr.workdays = 0
    payroll = Payroll(
        employee_id=1,
        competence=date(2026, 1, 1),
        payment_date=date(2026, 2, 5),
        common_hours=10,
        saturday_hours=0,
        sunday_hours=0,
        other_discounts=0,
        advance=0,
    )
    result = calculate_from_models(
        payroll, employee, rule, dsr, inss, irrf, reduction, params
    )
    assert result["total_dsr"] == Decimal("0.00")


def test_common_hours_cross_into_second_tier():
    employee, rule, dsr, inss, irrf, reduction, params = context()
    payroll = Payroll(
        employee_id=1,
        competence=date(2026, 1, 1),
        payment_date=date(2026, 2, 5),
        common_hours=Decimal("20.5"),
        common_minutes=0,
        saturday_hours=0,
        sunday_hours=0,
        other_discounts=0,
        advance=0,
    )
    result = calculate_from_models(
        payroll, employee, rule, dsr, inss, irrf, reduction, params
    )
    assert result["he_60_value"] == Decimal("727.27")
    assert result["he_65_value"] == Decimal("18.75")
    assert result["he_85_value"] == Decimal("0.00")


def test_irrf_reduction_zeros_tax_at_five_thousand():
    employee, rule, dsr, inss, irrf, reduction, params = context()
    payroll = Payroll(
        employee_id=1,
        competence=date(2026, 1, 1),
        payment_date=date(2026, 2, 5),
        common_hours=0,
        saturday_hours=0,
        sunday_hours=0,
        other_discounts=0,
        advance=0,
    )
    result = calculate_from_models(
        payroll, employee, rule, dsr, inss, irrf, reduction, params
    )
    assert result["gross_with_he"] == Decimal("5000.00")
    assert result["irrf_gross"] == Decimal("312.89")
    assert result["irrf_reduction"] == Decimal("312.890000")
    assert result["irrf_discount"] == Decimal("0.00")


def test_irrf_rejects_an_incomplete_last_bracket():
    brackets = [
        IrrfBracket(
            position=1, min_value=0, max_value=Decimal("2428.80"), rate=0, deduction=0
        ),
    ]
    with pytest.raises(BusinessRuleError, match="última faixa"):
        calculate_irrf_bracket(Decimal("3000"), brackets)
