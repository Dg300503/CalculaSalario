#!/bin/sh
set -eu

is_true() {
    case "${1:-}" in
        1|true|TRUE|yes|YES|on|ON|sim|SIM) return 0 ;;
        *) return 1 ;;
    esac
}

python -m scripts.check_config
python -m scripts.wait_for_db
export AUTO_INIT_DB=false

if is_true "${RUN_MIGRATIONS:-true}"; then
    echo "Aplicando migrações do banco..."
    alembic upgrade head
fi

if is_true "${SEED_ON_STARTUP:-true}"; then
    echo "Verificando dados iniciais..."
    python -m scripts.seed_database
fi

set -- uvicorn app.main:app \
    --host "${HOST:-0.0.0.0}" \
    --port "${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-1}"

if is_true "${PROXY_HEADERS:-true}"; then
    set -- "$@" --proxy-headers --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}"
fi

exec "$@"
