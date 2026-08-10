from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "data" / "folha.db"
if not source.exists():
    raise SystemExit(
        f"Banco SQLite não encontrado: {source}\n"
        "No modo Docker/PostgreSQL, use: python scripts/docker_db.py backup"
    )
backup_dir = ROOT / "backups"
backup_dir.mkdir(parents=True, exist_ok=True)
destination = backup_dir / f"folha_{datetime.now():%Y%m%d_%H%M%S}.db"
shutil.copy2(source, destination)
print(destination)
