#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
  . .venv/bin/activate
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
else
  . .venv/bin/activate
fi

if [ ! -f .env ]; then
  python scripts/prepare_env.py
fi

printf '\nSistema disponível em http://localhost:8000\nUse Ctrl+C para encerrar.\n'
exec python -m app
