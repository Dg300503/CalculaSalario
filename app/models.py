from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

MONEY = Numeric(14, 2)
PRECISE_MONEY = Numeric(18, 6)
HOURS = Numeric(12, 3)
RATE = Numeric(10, 6)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'operator', 'viewer')", name="ck_user_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20), default="operator")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    audit_entries: Mapped[list["AuditLog"]] = relationship(back_populates="user")


class Employee(TimestampMixin, Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    registration_code: Mapped[str | None] = mapped_column(
        String(40), unique=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(180), index=True)
    cpf: Mapped[str | None] = mapped_column(String(20), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    gross_salary: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    monthly_hours: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("220"))
    dependents: Mapped[int] = mapped_column(Integer, default=0)
    legal_irrf_deductions: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    transport_discount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    food_basket_discount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    health_plan_discount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    payrolls: Mapped[list["Payroll"]] = relationship(back_populates="employee")


class DsrCalendar(TimestampMixin, Base):
    __tablename__ = "dsr_calendars"

    id: Mapped[int] = mapped_column(primary_key=True)
    competence: Mapped[date] = mapped_column(Date, unique=True, index=True)
    workdays: Mapped[int] = mapped_column(Integer, default=0)
    sundays_holidays: Mapped[int] = mapped_column(Integer, default=0)
    observation: Mapped[str | None] = mapped_column(Text, nullable=True)

    payrolls: Mapped[list["Payroll"]] = relationship(back_populates="dsr_calendar")


class OvertimeRule(TimestampMixin, Base):
    __tablename__ = "overtime_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    valid_from: Mapped[date] = mapped_column(Date, unique=True, index=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    common_tier1_limit: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("20"))
    common_tier2_limit: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("20"))
    common_tier1_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0.60"))
    common_tier2_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0.65"))
    common_tier3_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0.85"))
    saturday_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0.75"))
    sunday_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("1.00"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    payrolls: Mapped[list["Payroll"]] = relationship(back_populates="overtime_rule")


class InssTable(TimestampMixin, Base):
    __tablename__ = "inss_tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    valid_from: Mapped[date] = mapped_column(Date, unique=True, index=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    brackets: Mapped[list["InssBracket"]] = relationship(
        back_populates="table",
        cascade="all, delete-orphan",
        order_by="InssBracket.position",
    )
    payrolls: Mapped[list["Payroll"]] = relationship(back_populates="inss_table")


class InssBracket(TimestampMixin, Base):
    __tablename__ = "inss_brackets"
    __table_args__ = (
        UniqueConstraint("table_id", "position", name="uq_inss_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    table_id: Mapped[int] = mapped_column(
        ForeignKey("inss_tables.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    min_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    max_value: Mapped[Decimal] = mapped_column(MONEY)
    rate: Mapped[Decimal] = mapped_column(RATE)
    max_contribution: Mapped[Decimal] = mapped_column(MONEY)

    table: Mapped[InssTable] = relationship(back_populates="brackets")


class IrrfTable(TimestampMixin, Base):
    __tablename__ = "irrf_tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    valid_from: Mapped[date] = mapped_column(Date, unique=True, index=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    brackets: Mapped[list["IrrfBracket"]] = relationship(
        back_populates="table",
        cascade="all, delete-orphan",
        order_by="IrrfBracket.position",
    )
    payrolls: Mapped[list["Payroll"]] = relationship(back_populates="irrf_table")


class IrrfBracket(TimestampMixin, Base):
    __tablename__ = "irrf_brackets"
    __table_args__ = (
        UniqueConstraint("table_id", "position", name="uq_irrf_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    table_id: Mapped[int] = mapped_column(
        ForeignKey("irrf_tables.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    min_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    max_value: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    rate: Mapped[Decimal] = mapped_column(RATE)
    deduction: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))

    table: Mapped[IrrfTable] = relationship(back_populates="brackets")


class IrrfReductionTable(TimestampMixin, Base):
    __tablename__ = "irrf_reduction_tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    valid_from: Mapped[date] = mapped_column(Date, unique=True, index=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    brackets: Mapped[list["IrrfReductionBracket"]] = relationship(
        back_populates="table",
        cascade="all, delete-orphan",
        order_by="IrrfReductionBracket.position",
    )
    payrolls: Mapped[list["Payroll"]] = relationship(
        back_populates="irrf_reduction_table"
    )


class IrrfReductionBracket(TimestampMixin, Base):
    __tablename__ = "irrf_reduction_brackets"
    __table_args__ = (
        UniqueConstraint("table_id", "position", name="uq_irrf_reduction_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    table_id: Mapped[int] = mapped_column(
        ForeignKey("irrf_reduction_tables.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    min_income: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    max_income: Mapped[Decimal] = mapped_column(MONEY)
    flat_cap: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    formula_constant: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    formula_factor: Mapped[Decimal | None] = mapped_column(RATE, nullable=True)

    table: Mapped[IrrfReductionTable] = relationship(back_populates="brackets")


class TaxParameterSet(TimestampMixin, Base):
    __tablename__ = "tax_parameter_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    valid_from: Mapped[date] = mapped_column(Date, unique=True, index=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    dependent_deduction: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    simplified_discount_limit: Mapped[Decimal] = mapped_column(
        MONEY, default=Decimal("0")
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    payrolls: Mapped[list["Payroll"]] = relationship(back_populates="tax_parameter_set")


class Payroll(TimestampMixin, Base):
    __tablename__ = "payrolls"
    __table_args__ = (
        UniqueConstraint(
            "employee_id", "competence", name="uq_payroll_employee_competence"
        ),
        CheckConstraint("status IN ('draft', 'closed')", name="ck_payroll_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), index=True
    )
    competence: Mapped[date] = mapped_column(Date, index=True)
    payment_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)

    common_hours: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    common_minutes: Mapped[int] = mapped_column(Integer, default=0)
    saturday_hours: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    saturday_minutes: Mapped[int] = mapped_column(Integer, default=0)
    sunday_hours: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    sunday_minutes: Mapped[int] = mapped_column(Integer, default=0)

    transport_discount_override: Mapped[Decimal | None] = mapped_column(
        MONEY, nullable=True
    )
    food_basket_discount_override: Mapped[Decimal | None] = mapped_column(
        MONEY, nullable=True
    )
    health_plan_discount_override: Mapped[Decimal | None] = mapped_column(
        MONEY, nullable=True
    )
    other_discounts: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    advance: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee_name_snapshot: Mapped[str | None] = mapped_column(
        String(180), nullable=True
    )
    gross_salary_snapshot: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    monthly_hours_snapshot: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    dependents_snapshot: Mapped[int] = mapped_column(Integer, default=0)
    legal_irrf_deductions_snapshot: Mapped[Decimal] = mapped_column(
        MONEY, default=Decimal("0")
    )
    transport_discount_snapshot: Mapped[Decimal] = mapped_column(
        MONEY, default=Decimal("0")
    )
    food_basket_discount_snapshot: Mapped[Decimal] = mapped_column(
        MONEY, default=Decimal("0")
    )
    health_plan_discount_snapshot: Mapped[Decimal] = mapped_column(
        MONEY, default=Decimal("0")
    )

    overtime_rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("overtime_rules.id", ondelete="RESTRICT"), nullable=True
    )
    dsr_calendar_id: Mapped[int | None] = mapped_column(
        ForeignKey("dsr_calendars.id", ondelete="RESTRICT"), nullable=True
    )
    inss_table_id: Mapped[int | None] = mapped_column(
        ForeignKey("inss_tables.id", ondelete="RESTRICT"), nullable=True
    )
    irrf_table_id: Mapped[int | None] = mapped_column(
        ForeignKey("irrf_tables.id", ondelete="RESTRICT"), nullable=True
    )
    irrf_reduction_table_id: Mapped[int | None] = mapped_column(
        ForeignKey("irrf_reduction_tables.id", ondelete="RESTRICT"), nullable=True
    )
    tax_parameter_set_id: Mapped[int | None] = mapped_column(
        ForeignKey("tax_parameter_sets.id", ondelete="RESTRICT"), nullable=True
    )

    common_hours_total: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    saturday_hours_total: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    sunday_hours_total: Mapped[Decimal] = mapped_column(HOURS, default=Decimal("0"))
    hourly_rate: Mapped[Decimal] = mapped_column(PRECISE_MONEY, default=Decimal("0"))

    he_60_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    he_65_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    he_85_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    common_he_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    saturday_he_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    sunday_he_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))

    dsr_common_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    dsr_saturday_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    dsr_sunday_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    total_dsr: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    total_he: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    gross_with_he: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))

    inss_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0"))
    inss_discount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))

    legal_deductions_total: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    deduction_used_irrf: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    irrf_base: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    irrf_rate: Mapped[Decimal] = mapped_column(RATE, default=Decimal("0"))
    irrf_deduction: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    irrf_gross: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    irrf_reduction: Mapped[Decimal] = mapped_column(PRECISE_MONEY, default=Decimal("0"))
    irrf_discount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))

    salary_after_inss: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    net_before_advance: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    payment_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))

    calculated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    calculation_version: Mapped[str] = mapped_column(String(30), default="1.0")
    calculation_details: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship(back_populates="payrolls")
    overtime_rule: Mapped[OvertimeRule | None] = relationship(back_populates="payrolls")
    dsr_calendar: Mapped[DsrCalendar | None] = relationship(back_populates="payrolls")
    inss_table: Mapped[InssTable | None] = relationship(back_populates="payrolls")
    irrf_table: Mapped[IrrfTable | None] = relationship(back_populates="payrolls")
    irrf_reduction_table: Mapped[IrrfReductionTable | None] = relationship(
        back_populates="payrolls"
    )
    tax_parameter_set: Mapped[TaxParameterSet | None] = relationship(
        back_populates="payrolls"
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity: Mapped[str] = mapped_column(String(80), index=True)
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    user: Mapped[User | None] = relationship(back_populates="audit_entries")
