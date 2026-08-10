from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from app.database import DATABASE_URL, engine  # noqa: E402


def main() -> int:
    timeout = int(os.getenv("DB_WAIT_TIMEOUT", "60"))
    interval = float(os.getenv("DB_WAIT_INTERVAL", "2"))
    if timeout <= 0:
        raise SystemExit("DB_WAIT_TIMEOUT deve ser maior que zero.")
    if interval <= 0:
        raise SystemExit("DB_WAIT_INTERVAL deve ser maior que zero.")

    deadline = time.monotonic() + timeout
    safe_url = DATABASE_URL.render_as_string(hide_password=True)
    last_error = ""

    print(f"Aguardando banco de dados em {safe_url}...", flush=True)
    while time.monotonic() < deadline:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            print("Banco de dados disponível.", flush=True)
            return 0
        except SQLAlchemyError as exc:
            last_error = str(exc).splitlines()[0]
            time.sleep(interval)

    print(
        f"Banco de dados indisponível após {timeout}s. Último erro: {last_error}",
        file=sys.stderr,
        flush=True,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
