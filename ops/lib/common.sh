#!/usr/bin/env bash
set -Eeuo pipefail

readonly APP_ROOT="/opt/calcula-salario"
readonly SRC_DIR="${APP_ROOT}/src"
readonly COMPOSE_FILE="${SRC_DIR}/compose.production.yaml"
readonly ENV_DIR="/etc/calcula-salario"
readonly ENV_FILE="${ENV_DIR}/calcula-salario.env"
readonly BACKUP_DIR="/var/backups/calcula-salario"
readonly STATE_DIR="/var/lib/calcula-salario/deployments"
readonly LOCK_FILE="/run/lock/calcula-salario-maintenance.lock"
readonly LOG_FILE="/var/log/calcula-salario-deploy.log"
readonly HEALTH_URL="http://192.168.100.15:5181/api/health"
# Usada pelos comandos que importam esta biblioteca.
# shellcheck disable=SC2034
readonly REPOSITORY_URL="https://github.com/Dg300503/CalculaSalario.git"

log() {
    local message
    message="$(date --iso-8601=seconds) $*"
    printf '%s\n' "${message}" | tee -a "${LOG_FILE}"
}

die() {
    log "ERRO: $*"
    exit 1
}

require_root() {
    [[ "${EUID}" -eq 0 ]] || die "este comando deve ser executado como root"
}

require_commands() {
    local command_name
    for command_name in "$@"; do
        command -v "${command_name}" >/dev/null 2>&1 || die "comando ausente: ${command_name}"
    done
}

validate_version() {
    [[ "${1:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "versão inválida: ${1:-vazia}"
}

validate_sha() {
    [[ "${1:-}" =~ ^[0-9a-f]{40}$ ]] || die "SHA inválido"
}

ensure_layout() {
    install -d -m 0755 -o root -g root "${APP_ROOT}" "${STATE_DIR}"
    install -d -m 0700 -o root -g root "${ENV_DIR}" "${BACKUP_DIR}"
    touch "${LOG_FILE}"
    chown root:root "${LOG_FILE}"
    chmod 0600 "${LOG_FILE}"
}

require_runtime_files() {
    [[ -f "${COMPOSE_FILE}" ]] || die "Compose não encontrado: ${COMPOSE_FILE}"
    [[ -f "${ENV_FILE}" ]] || die "ambiente não encontrado: ${ENV_FILE}"
    [[ "$(stat -c '%a' "${ENV_FILE}")" == "600" ]] || die "ambiente deve ter modo 0600"
    [[ "$(stat -c '%U:%G' "${ENV_FILE}")" == "root:root" ]] || die "ambiente deve pertencer a root:root"
}

acquire_lock() {
    if [[ "${CALCULA_SALARIO_LOCK_HELD:-0}" == "1" ]]; then
        return
    fi
    exec 9>"${LOCK_FILE}"
    flock -n 9 || die "outra manutenção está em andamento"
    export CALCULA_SALARIO_LOCK_HELD=1
}

compose() {
    docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" "$@"
}

env_value() {
    local key="$1"
    awk -F= -v key="${key}" '$1 == key { sub(/^[^=]*=/, ""); print; exit }' "${ENV_FILE}"
}

set_env_value() {
    local key="$1"
    local value="$2"
    local temporary
    [[ "${key}" =~ ^[A-Z0-9_]+$ ]] || die "chave de ambiente inválida"
    [[ "${value}" != *$'\n'* ]] || die "valor de ambiente contém quebra de linha"
    temporary="$(mktemp "${ENV_FILE}.tmp.XXXXXX")"
    chmod 0600 "${temporary}"
    chown root:root "${temporary}"
    awk -v key="${key}" -v value="${value}" '
        BEGIN { found = 0 }
        index($0, key "=") == 1 { print key "=" value; found = 1; next }
        { print }
        END { if (!found) print key "=" value }
    ' "${ENV_FILE}" >"${temporary}"
    sync "${temporary}"
    mv -f "${temporary}" "${ENV_FILE}"
}

wait_for_health() {
    local payload
    for _ in $(seq 1 40); do
        if payload="$(curl --fail --silent --show-error --max-time 4 "${HEALTH_URL}" 2>/dev/null)" \
            && grep -Eq '"status"[[:space:]]*:[[:space:]]*"ok"' <<<"${payload}"; then
            return 0
        fi
        sleep 3
    done
    return 1
}

is_service_running() {
    [[ -n "$(compose ps --status running -q "$1" 2>/dev/null)" ]]
}
