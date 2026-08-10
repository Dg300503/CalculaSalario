from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.seed import seed_database  # noqa: E402


def main() -> None:
    with SessionLocal() as session:
        seed_database(session)
    print("Dados iniciais verificados.", flush=True)


if __name__ == "__main__":
    main()
