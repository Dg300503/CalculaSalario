from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_TEST_DIR = Path(tempfile.mkdtemp(prefix="folha_testes_"))
_TEST_DB = _TEST_DIR / "folha_testes.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SECRET_KEY"] = "chave-de-testes-com-tamanho-suficiente"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "admin123"
os.environ["SEED_DEMO_DATA"] = "true"

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.seed import seed_database  # noqa: E402


@pytest.fixture()
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session)
    yield
    Base.metadata.drop_all(bind=engine)
