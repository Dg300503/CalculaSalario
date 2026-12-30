from __future__ import annotations

import os
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .calculations import apply_calculation
from .contagem_2027 import cadastrar_calendario
from .models import (
    AppSetting,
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
from .security import hash_password

URL_INSS = "https://www.gov.br/inss/pt-br/direitos-e-deveres/inscricao-e-contribuicao/tabela-de-contribuicao-mensal"
URL_IRRF = (
    "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026"
)
URL_REDUCTION = (
    "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm"
)


def _env_bool(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "sim"}


def ensure_admin(session: Session) -> User:
    existing_count = session.scalar(select(func.count()).select_from(User)) or 0
    if existing_count:
        return session.scalars(select(User).order_by(User.id)).first()
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD", "")
    if not password:
        raise RuntimeError(
            "ADMIN_PASSWORD não foi definida. Execute python scripts/prepare_env.py "
            "ou configure a variável antes da primeira inicialização."
        )
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env in {"prod", "production", "producao", "produção"} and len(password) < 12:
        raise RuntimeError(
            "ADMIN_PASSWORD deve ter pelo menos 12 caracteres em produção."
        )
    admin = User(
        username=username,
        full_name="Administrador",
        password_hash=hash_password(password),
        role="admin",
        active=True,
    )
    session.add(admin)
    session.commit()
    session.refresh(admin)
    return admin


def seed_database(session: Session) -> None:
    ensure_admin(session)
    if not session.get(AppSetting, "dsr_contagem_2027"):
        cadastrar_calendario(session)
        session.add(AppSetting(key="dsr_contagem_2027", value="1"))
        session.commit()

    if session.get(AppSetting, "seeded_business_data_v1"):
        return

    overtime = OvertimeRule(
        name="Regra de horas extras 2026",
        valid_from=date(2026, 1, 1),
        common_tier1_limit=Decimal("20"),
        common_tier2_limit=Decimal("20"),
        common_tier1_rate=Decimal("0.60"),
        common_tier2_rate=Decimal("0.65"),
        common_tier3_rate=Decimal("0.85"),
        saturday_rate=Decimal("0.75"),
        sunday_rate=Decimal("1.00"),
        notes="Comum: primeiras 20h a 60%, próximas 20h a 65% e excedente a 85%; sábado 75%; domingo 100%.",
    )
    session.add(overtime)

    inss = InssTable(
        name="INSS 2026 - empregado",
        valid_from=date(2026, 1, 1),
        source_url=URL_INSS,
        notes="Tabela progressiva para empregado, empregado doméstico e trabalhador avulso.",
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
    session.add(inss)

    irrf = IrrfTable(
        name="IRRF mensal 2026",
        valid_from=date(2026, 1, 1),
        source_url=URL_IRRF,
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
    session.add(irrf)

    reduction = IrrfReductionTable(
        name="Redução mensal do IRRF 2026",
        valid_from=date(2026, 1, 1),
        source_url=URL_REDUCTION,
        brackets=[
            IrrfReductionBracket(
                position=1,
                min_income=0,
                max_income=Decimal("5000.00"),
                flat_cap=Decimal("312.89"),
            ),
            IrrfReductionBracket(
                position=2,
                min_income=Decimal("5000.01"),
                max_income=Decimal("7350.00"),
                formula_constant=Decimal("978.62"),
                formula_factor=Decimal("0.133145"),
            ),
        ],
    )
    session.add(reduction)

    parameters = TaxParameterSet(
        name="Parâmetros IRRF 2026",
        valid_from=date(2026, 1, 1),
        dependent_deduction=Decimal("189.59"),
        simplified_discount_limit=Decimal("607.20"),
        source_url=URL_IRRF,
    )
    session.add(parameters)

    dsr = DsrCalendar(
        competence=date(2026, 1, 1),
        workdays=19,
        sundays_holidays=6,
        observation="Valores do modelo original; ajuste conforme o calendário e os feriados locais.",
    )
    session.add(dsr)

    demo_default = os.getenv("APP_ENV", "development").strip().lower() not in {
        "prod",
        "production",
        "producao",
        "produção",
    }
    seed_demo = _env_bool("SEED_DEMO_DATA", demo_default)

    if seed_demo:
        employee_without_salary = Employee(
            registration_code="001",
            name="Funcionário sem salário",
            gross_salary=Decimal("0"),
            monthly_hours=Decimal("220"),
            food_basket_discount=Decimal("5"),
            health_plan_discount=Decimal("30"),
            notes="Salário não informado no modelo original.",
        )
        demo_employee = Employee(
            registration_code="002",
            name="Funcionário demonstração",
            gross_salary=Decimal("5000"),
            monthly_hours=Decimal("220"),
            food_basket_discount=Decimal("5"),
            health_plan_discount=Decimal("30"),
        )
        session.add_all([employee_without_salary, demo_employee])

    session.add(AppSetting(key="seeded_business_data_v1", value="1"))
    session.commit()

    if seed_demo:
        demo_employee = session.scalars(
            select(Employee).where(Employee.registration_code == "002")
        ).first()
        exists = session.scalars(
            select(Payroll).where(
                Payroll.employee_id == demo_employee.id,
                Payroll.competence == date(2026, 1, 1),
            )
        ).first()
        if not exists:
            payroll = Payroll(
                employee_id=demo_employee.id,
                competence=date(2026, 1, 1),
                payment_date=date(2026, 2, 5),
                common_hours=Decimal("43.266"),
                saturday_hours=Decimal("18.53"),
                sunday_hours=Decimal("44.5"),
                advance=Decimal("2000"),
                status="draft",
                notes="Registro demonstrativo importado do modelo da planilha.",
            )
            session.add(payroll)
            session.flush()
            apply_calculation(session, payroll)
            session.commit()
