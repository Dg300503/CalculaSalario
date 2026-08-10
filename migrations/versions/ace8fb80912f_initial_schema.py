"""Esquema inicial do CalculaSalario.

Revision ID: ace8fb80912f
Revises:
Create Date: 2026-08-10
"""

from typing import Sequence, Union

from alembic import op

from app.database import Base
from app import models  # noqa: F401

revision: str = "ace8fb80912f"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria o esquema inicial a partir dos metadados versionados."""
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    """Remove o esquema inicial em ambientes descartáveis."""
    Base.metadata.drop_all(bind=op.get_bind())
