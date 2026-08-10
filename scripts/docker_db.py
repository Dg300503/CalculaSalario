from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = ROOT / "backups"
REMOTE_BACKUP = "/tmp/calcula_salario.backup"


def run(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        check=check,
        text=True,
    )


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run("docker", "compose", *args, check=check)


def backup(output: Path | None) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    destination = (
        output or BACKUP_DIR / f"folha_postgres_{datetime.now():%Y%m%d_%H%M%S}.backup"
    )
    destination = destination.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    compose(
        "exec",
        "-T",
        "db",
        "sh",
        "-c",
        f'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f {REMOTE_BACKUP}',
    )
    try:
        compose("cp", f"db:{REMOTE_BACKUP}", str(destination))
    finally:
        compose("exec", "-T", "db", "rm", "-f", REMOTE_BACKUP, check=False)

    if not destination.exists() or destination.stat().st_size == 0:
        raise RuntimeError("O backup foi criado vazio ou não foi copiado.")
    return destination


def restore(source: Path) -> None:
    source = source.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Backup não encontrado: {source}")

    compose("cp", str(source), f"db:{REMOTE_BACKUP}")
    app_stopped = False
    try:
        compose("stop", "app")
        app_stopped = True
        compose(
            "exec",
            "-T",
            "db",
            "sh",
            "-c",
            f'pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" '
            f'-d "$POSTGRES_DB" {REMOTE_BACKUP}',
        )
    finally:
        compose("exec", "-T", "db", "rm", "-f", REMOTE_BACKUP, check=False)
        if app_stopped:
            compose("start", "app", check=False)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backup e restauração do PostgreSQL do Docker Compose."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup_parser = subparsers.add_parser(
        "backup", help="Cria um backup no formato custom do pg_dump."
    )
    backup_parser.add_argument(
        "--output", type=Path, help="Arquivo de destino opcional."
    )

    restore_parser = subparsers.add_parser(
        "restore", help="Restaura um backup e reinicia a aplicação."
    )
    restore_parser.add_argument(
        "source", type=Path, help="Arquivo .backup criado por este script."
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "backup":
            destination = backup(args.output)
            print(destination)
        else:
            restore(args.source)
            print("Restauração concluída.")
    except (FileNotFoundError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
