from __future__ import annotations

import re
from io import BytesIO
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app import __version__
from app.database import SessionLocal
from app.main import app
from app.models import AuditLog, Employee, InssTable, Payroll, User
from app.security import hash_password


def csrf_from(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match, "token CSRF não encontrado"
    return match.group(1)


def login(
    client: TestClient, username: str = "admin", password: str = "admin123"
) -> str:
    page = client.get("/login")
    assert page.status_code == 200
    token = csrf_from(page.text)
    response = client.post(
        "/login",
        data={"csrf_token": token, "username": username, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303
    authenticated_page = client.get("/")
    assert authenticated_page.status_code == 200
    return csrf_from(authenticated_page.text)


def test_authenticated_pages_api_and_exports(clean_database):
    with TestClient(app) as client:
        login(client)
        paths = [
            "/",
            "/folhas",
            "/folhas/nova",
            "/funcionarios",
            "/funcionarios/novo",
            "/calendario-dsr",
            "/calendario-dsr/novo",
            "/regras-horas-extras",
            "/regras-horas-extras/nova",
            "/tabelas/inss",
            "/tabelas/irrf",
            "/tabelas/reducao-irrf",
            "/tabelas/parametros-irrf",
            "/usuarios",
            "/auditoria",
            "/minha-conta/senha",
        ]
        for path in paths:
            response = client.get(path)
            assert response.status_code == 200, path

        with SessionLocal() as db:
            payroll_id = db.scalar(select(Payroll.id).order_by(Payroll.id))

        api_response = client.get(f"/api/payrolls/{payroll_id}")
        assert api_response.status_code == 200
        assert api_response.json()["totals"]["payment"] == 5955.23

        export = client.get("/relatorios/folha.xlsx")
        assert export.status_code == 200
        workbook = load_workbook(BytesIO(export.content), data_only=True)
        assert workbook.sheetnames == [
            "Folha de Pagamentos",
            "Resumo DSR",
            "Referências",
        ]
        assert workbook["Folha de Pagamentos"]["A2"].value == "Funcionário demonstração"

        statement = client.get(f"/relatorios/folha/{payroll_id}/espelho.xlsx")
        assert statement.status_code == 200
        statement_workbook = load_workbook(BytesIO(statement.content), data_only=True)
        assert (
            statement_workbook["Espelho da Folha"]["A1"].value
            == "Espelho da Folha de Pagamento"
        )


def test_employee_crud_creates_audit_entry(clean_database):
    with TestClient(app) as client:
        token = login(client)
        response = client.post(
            "/funcionarios/novo",
            data={
                "csrf_token": token,
                "registration_code": "003",
                "name": "Marina",
                "cpf": "",
                "job_title": "Analista",
                "gross_salary": "4200.00",
                "monthly_hours": "220",
                "dependents": "1",
                "legal_irrf_deductions": "0",
                "transport_discount": "50",
                "food_basket_discount": "5",
                "health_plan_discount": "30",
                "active": "on",
                "notes": "Cadastro de teste",
            },
            follow_redirects=False,
        )
        assert response.status_code == 303

        with SessionLocal() as db:
            employee = db.scalar(
                select(Employee).where(Employee.registration_code == "003")
            )
            assert employee is not None
            assert str(employee.gross_salary) == "4200.00"
            audit = db.scalar(
                select(AuditLog).where(
                    AuditLog.action == "create",
                    AuditLog.entity == "employee",
                    AuditLog.entity_id == str(employee.id),
                )
            )
            assert audit is not None
            employee_id = employee.id

        response = client.post(
            f"/funcionarios/{employee_id}/editar",
            data={
                "csrf_token": token,
                "registration_code": "003",
                "name": "Marina Silva",
                "cpf": "",
                "job_title": "Analista Sênior",
                "gross_salary": "4500",
                "monthly_hours": "220",
                "dependents": "1",
                "legal_irrf_deductions": "0",
                "transport_discount": "50",
                "food_basket_discount": "5",
                "health_plan_discount": "30",
                "active": "on",
                "notes": "Atualizado",
            },
            follow_redirects=False,
        )
        assert response.status_code == 303
        with SessionLocal() as db:
            employee = db.get(Employee, employee_id)
            assert employee.name == "Marina Silva"
            assert str(employee.gross_salary) == "4500.00"

        response = client.post(
            f"/funcionarios/{employee_id}/excluir",
            data={"csrf_token": token},
            follow_redirects=False,
        )
        assert response.status_code == 303
        with SessionLocal() as db:
            assert db.get(Employee, employee_id) is None


def test_closed_payroll_is_idempotent_and_locks_used_tax_table(clean_database):
    with TestClient(app) as client:
        token = login(client)
        with SessionLocal() as db:
            payroll = db.scalar(select(Payroll).order_by(Payroll.id))
            payroll_id = payroll.id

        first_close = client.post(
            f"/folhas/{payroll_id}/fechar",
            data={"csrf_token": token},
            follow_redirects=False,
        )
        assert first_close.status_code == 303

        with SessionLocal() as db:
            payroll = db.get(Payroll, payroll_id)
            original_payment = payroll.payment_amount
            inss_id = payroll.inss_table_id
            employee = db.get(Employee, payroll.employee_id)
            employee.gross_salary = 9000
            db.commit()

        second_close = client.post(
            f"/folhas/{payroll_id}/fechar",
            data={"csrf_token": token},
            follow_redirects=False,
        )
        assert second_close.status_code == 303
        with SessionLocal() as db:
            payroll = db.get(Payroll, payroll_id)
            assert payroll.status == "closed"
            assert payroll.payment_amount == original_payment
            table = db.get(InssTable, inss_id)
            original_name = table.name

        edit = client.post(
            f"/tabelas/inss/{inss_id}/editar",
            data={
                "csrf_token": token,
                "name": "Tabela indevidamente alterada",
                "valid_from": "2026-01-01",
                "valid_to": "",
                "source_url": "",
                "notes": "",
                "active": "on",
            },
            follow_redirects=False,
        )
        assert edit.status_code == 422
        assert "folha fechada" in edit.text.lower()
        with SessionLocal() as db:
            assert db.get(InssTable, inss_id).name == original_name


def test_viewer_cannot_open_write_pages(clean_database):
    with SessionLocal() as db:
        db.add(
            User(
                username="consulta",
                full_name="Usuário Consulta",
                password_hash=hash_password("consulta123"),
                role="viewer",
                active=True,
            )
        )
        db.commit()

    with TestClient(app) as client:
        login(client, "consulta", "consulta123")
        assert client.get("/funcionarios").status_code == 200
        assert client.get("/funcionarios/novo").status_code == 403
        assert client.get("/usuarios").status_code == 403


def test_last_active_admin_cannot_be_demoted(clean_database):
    with TestClient(app) as client:
        token = login(client)
        with SessionLocal() as db:
            admin = db.scalar(select(User).where(User.username == "admin"))
            admin_id = admin.id

        response = client.post(
            f"/usuarios/{admin_id}/editar",
            data={
                "csrf_token": token,
                "username": "admin",
                "full_name": "Administrador",
                "role": "operator",
                "password": "",
                "active": "on",
            },
            follow_redirects=False,
        )
        assert response.status_code == 422
        assert "último administrador ativo" in response.text.lower()
        with SessionLocal() as db:
            admin = db.get(User, admin_id)
            assert admin.role == "admin"
            assert admin.active is True


def test_health_endpoint_is_public_and_checks_database(clean_database):
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_health_endpoint_reports_database_failure(clean_database):
    failure = OperationalError("SELECT 1", {}, RuntimeError("database offline"))
    with patch("app.routes.api.check_database", side_effect=failure):
        with TestClient(app) as client:
            response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["database"] == "unavailable"


def test_api_requires_authentication(clean_database):
    with TestClient(app) as client:
        response = client.get("/api/payrolls/1")
        assert response.status_code == 401
        assert response.json()["detail"] == "Autenticação necessária."
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["version"] == __version__
