from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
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
    User,
)
from tests.test_web import login


def post(client: TestClient, path: str, token: str, data: dict[str, str]):
    response = client.post(
        path, data={"csrf_token": token, **data}, follow_redirects=False
    )
    assert response.status_code == 303, (
        f"{path}: {response.status_code} {response.text[:300]}"
    )
    return response


def test_dsr_overtime_parameters_and_users_crud(clean_database):
    with TestClient(app) as client:
        token = login(client)

        post(
            client,
            "/calendario-dsr/novo",
            token,
            {
                "competence": "2026-02",
                "workdays": "20",
                "sundays_holidays": "4",
                "observation": "Inicial",
            },
        )
        with SessionLocal() as db:
            dsr = db.scalar(
                select(DsrCalendar).where(DsrCalendar.competence == "2026-02-01")
            )
            assert dsr is not None
            dsr_id = dsr.id
        post(
            client,
            f"/calendario-dsr/{dsr_id}/editar",
            token,
            {
                "competence": "2026-02",
                "workdays": "19",
                "sundays_holidays": "5",
                "observation": "Revisado",
            },
        )
        with SessionLocal() as db:
            assert db.get(DsrCalendar, dsr_id).workdays == 19
        post(client, f"/calendario-dsr/{dsr_id}/excluir", token, {})
        with SessionLocal() as db:
            assert db.get(DsrCalendar, dsr_id) is None

        overtime_data = {
            "name": "Regra 2027",
            "valid_from": "2027-01-01",
            "valid_to": "",
            "common_tier1_limit": "20",
            "common_tier2_limit": "20",
            "common_tier1_rate": "60",
            "common_tier2_rate": "65",
            "common_tier3_rate": "85",
            "saturday_rate": "75",
            "sunday_rate": "100",
            "active": "on",
            "notes": "",
        }
        post(client, "/regras-horas-extras/nova", token, overtime_data)
        with SessionLocal() as db:
            rule = db.scalar(
                select(OvertimeRule).where(OvertimeRule.name == "Regra 2027")
            )
            rule_id = rule.id
        post(
            client,
            f"/regras-horas-extras/{rule_id}/editar",
            token,
            {**overtime_data, "name": "Regra 2027 revisada", "saturday_rate": "80"},
        )
        with SessionLocal() as db:
            rule = db.get(OvertimeRule, rule_id)
            assert rule.name == "Regra 2027 revisada"
            assert rule.saturday_rate == Decimal("0.800000")
        post(client, f"/regras-horas-extras/{rule_id}/excluir", token, {})
        with SessionLocal() as db:
            assert db.get(OvertimeRule, rule_id) is None

        parameter_data = {
            "name": "Parâmetros 2027",
            "valid_from": "2027-01-01",
            "valid_to": "",
            "dependent_deduction": "200",
            "simplified_discount_limit": "650",
            "source_url": "https://example.invalid/fonte",
            "notes": "",
            "active": "on",
        }
        post(client, "/tabelas/parametros-irrf/novo", token, parameter_data)
        with SessionLocal() as db:
            params = db.scalar(
                select(TaxParameterSet).where(TaxParameterSet.name == "Parâmetros 2027")
            )
            params_id = params.id
        post(
            client,
            f"/tabelas/parametros-irrf/{params_id}/editar",
            token,
            {
                **parameter_data,
                "name": "Parâmetros 2027 revisados",
                "dependent_deduction": "210",
            },
        )
        with SessionLocal() as db:
            params = db.get(TaxParameterSet, params_id)
            assert params.name == "Parâmetros 2027 revisados"
            assert params.dependent_deduction == Decimal("210.00")
        post(client, f"/tabelas/parametros-irrf/{params_id}/excluir", token, {})
        with SessionLocal() as db:
            assert db.get(TaxParameterSet, params_id) is None

        user_data = {
            "username": "operador1",
            "full_name": "Operador Um",
            "role": "operator",
            "password": "senha1234",
            "active": "on",
        }
        post(client, "/usuarios/novo", token, user_data)
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.username == "operador1"))
            user_id = user.id
        post(
            client,
            f"/usuarios/{user_id}/editar",
            token,
            {
                **user_data,
                "full_name": "Operador Revisado",
                "role": "viewer",
                "password": "",
            },
        )
        with SessionLocal() as db:
            user = db.get(User, user_id)
            assert user.full_name == "Operador Revisado"
            assert user.role == "viewer"
        post(client, f"/usuarios/{user_id}/excluir", token, {})
        with SessionLocal() as db:
            assert db.get(User, user_id) is None


def test_tax_table_and_bracket_crud_for_all_kinds(clean_database):
    cases = [
        (
            "inss",
            InssTable,
            InssBracket,
            {
                "position": "1",
                "min_value": "0",
                "max_value": "1000",
                "rate": "7.5",
                "max_contribution": "75",
            },
            {
                "position": "1",
                "min_value": "0",
                "max_value": "1100",
                "rate": "7.5",
                "max_contribution": "82.50",
            },
        ),
        (
            "irrf",
            IrrfTable,
            IrrfBracket,
            {
                "position": "1",
                "min_value": "0",
                "max_value": "",
                "rate": "0",
                "deduction": "0",
            },
            {
                "position": "1",
                "min_value": "0",
                "max_value": "",
                "rate": "1",
                "deduction": "0",
            },
        ),
        (
            "reducao-irrf",
            IrrfReductionTable,
            IrrfReductionBracket,
            {
                "position": "1",
                "min_income": "0",
                "max_income": "5000",
                "flat_cap": "300",
                "formula_constant": "",
                "formula_factor": "",
            },
            {
                "position": "1",
                "min_income": "0",
                "max_income": "5000",
                "flat_cap": "312.89",
                "formula_constant": "",
                "formula_factor": "",
            },
        ),
    ]
    with TestClient(app) as client:
        token = login(client)
        for index, (
            kind,
            table_model,
            bracket_model,
            create_bracket,
            edit_bracket,
        ) in enumerate(cases, 1):
            name = f"Tabela CRUD {kind}"
            version_data = {
                "name": name,
                "valid_from": f"202{6 + index}-07-01",
                "valid_to": "",
                "source_url": "https://example.invalid/fonte",
                "notes": "",
                "active": "on",
            }
            post(client, f"/tabelas/{kind}/nova", token, version_data)
            with SessionLocal() as db:
                version = db.scalar(select(table_model).where(table_model.name == name))
                version_id = version.id

            revised_name = f"{name} revisada"
            post(
                client,
                f"/tabelas/{kind}/{version_id}/editar",
                token,
                {**version_data, "name": revised_name},
            )
            with SessionLocal() as db:
                assert db.get(table_model, version_id).name == revised_name

            post(
                client,
                f"/tabelas/{kind}/{version_id}/faixas/nova",
                token,
                create_bracket,
            )
            with SessionLocal() as db:
                bracket = db.scalar(
                    select(bracket_model).where(bracket_model.table_id == version_id)
                )
                bracket_id = bracket.id

            post(
                client,
                f"/tabelas/{kind}/faixas/{bracket_id}/editar",
                token,
                edit_bracket,
            )
            with SessionLocal() as db:
                assert db.get(bracket_model, bracket_id) is not None

            post(client, f"/tabelas/{kind}/faixas/{bracket_id}/excluir", token, {})
            with SessionLocal() as db:
                assert db.get(bracket_model, bracket_id) is None

            post(client, f"/tabelas/{kind}/{version_id}/excluir", token, {})
            with SessionLocal() as db:
                assert db.get(table_model, version_id) is None


def test_payroll_full_lifecycle(clean_database):
    with SessionLocal() as db:
        employee = Employee(
            registration_code="LIFE",
            name="Funcionário Ciclo",
            gross_salary=Decimal("4000"),
            monthly_hours=Decimal("220"),
            dependents=0,
            legal_irrf_deductions=0,
            transport_discount=0,
            food_basket_discount=5,
            health_plan_discount=30,
            active=True,
        )
        db.add(employee)
        db.commit()
        employee_id = employee.id

    with TestClient(app) as client:
        token = login(client)
        form = {
            "employee_id": str(employee_id),
            "competence": "2026-01",
            "payment_date": "2026-02-05",
            "common_hours": "10",
            "common_minutes": "30",
            "saturday_hours": "2",
            "saturday_minutes": "0",
            "sunday_hours": "1",
            "sunday_minutes": "0",
            "transport_discount_override": "",
            "food_basket_discount_override": "",
            "health_plan_discount_override": "",
            "other_discounts": "25",
            "advance": "500",
            "notes": "Ciclo completo",
        }
        response = post(client, "/folhas/nova", token, form)
        assert response.headers["location"].startswith("/folhas/")
        with SessionLocal() as db:
            payroll = db.scalar(
                select(Payroll).where(Payroll.employee_id == employee_id)
            )
            payroll_id = payroll.id
            first_total = payroll.total_he
            assert payroll.status == "draft"
            assert first_total > 0

        post(
            client,
            f"/folhas/{payroll_id}/editar",
            token,
            {**form, "common_hours": "12"},
        )
        with SessionLocal() as db:
            payroll = db.get(Payroll, payroll_id)
            assert payroll.total_he > first_total

        post(client, f"/folhas/{payroll_id}/fechar", token, {})
        with SessionLocal() as db:
            assert db.get(Payroll, payroll_id).status == "closed"

        post(client, f"/folhas/{payroll_id}/reabrir", token, {})
        with SessionLocal() as db:
            assert db.get(Payroll, payroll_id).status == "draft"

        post(client, f"/folhas/{payroll_id}/excluir", token, {})
        with SessionLocal() as db:
            assert db.get(Payroll, payroll_id) is None
