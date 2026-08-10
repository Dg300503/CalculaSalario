#!/usr/bin/env bash
set -Eeuo pipefail

[[ "${EUID}" -eq 0 ]] || { echo "Execute com sudo." >&2; exit 1; }
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

for command_name in install openssl git docker flock curl; do
    command -v "${command_name}" >/dev/null 2>&1 || { echo "Comando ausente: ${command_name}" >&2; exit 1; }
done
docker compose version >/dev/null

install -d -m 0755 -o root -g root /opt/calcula-salario /var/lib/calcula-salario/deployments
install -d -m 0700 -o root -g root /etc/calcula-salario /var/backups/calcula-salario
install -d -m 0755 -o root -g root /usr/local/lib/calcula-salario
install -m 0644 -o root -g root "${REPO_ROOT}/ops/lib/common.sh" /usr/local/lib/calcula-salario/common.sh
for script_name in calcula-salario-deploy calcula-salario-backup calcula-salario-restore calcula-salario-rollback calcula-salario-export-backup; do
    install -m 0755 -o root -g root "${REPO_ROOT}/ops/${script_name}" "/usr/local/sbin/${script_name}"
done
touch /var/log/calcula-salario-deploy.log
chown root:root /var/log/calcula-salario-deploy.log
chmod 0600 /var/log/calcula-salario-deploy.log

if [[ ! -d /opt/calcula-salario/src/.git ]]; then
    if [[ -e /opt/calcula-salario/src ]]; then
        echo "/opt/calcula-salario/src existe e não é um clone Git." >&2
        exit 1
    fi
    git clone --no-checkout https://github.com/Dg300503/CalculaSalario.git /opt/calcula-salario/src
fi

env_file=/etc/calcula-salario/calcula-salario.env
if [[ ! -e "${env_file}" ]]; then
    admin_password="$(openssl rand -base64 24 | tr -d '\n')"
    postgres_password="$(openssl rand -base64 32 | tr -d '\n')"
    secret_key="$(openssl rand -hex 48)"
    umask 077
    {
        echo 'COMPOSE_PROJECT_NAME=calcula-salario'
        echo 'CALCULA_SALARIO_IMAGE_TAG=1.1.1'
        echo 'CALCULA_SALARIO_BIND_IP=192.168.100.15'
        echo 'APP_PORT=5181'
        echo 'APP_ENV=production'
        echo "SECRET_KEY=${secret_key}"
        echo 'HTTPS_ONLY=false'
        echo 'ADMIN_USERNAME=admin'
        echo "ADMIN_PASSWORD=${admin_password}"
        echo 'SEED_DEMO_DATA=false'
        echo 'POSTGRES_DB=folha'
        echo 'POSTGRES_USER=folha'
        echo "POSTGRES_PASSWORD=${postgres_password}"
        echo 'WEB_CONCURRENCY=1'
        echo 'DB_CONNECT_TIMEOUT=10'
        echo 'DB_WAIT_TIMEOUT=60'
        echo 'DB_WAIT_INTERVAL=2'
        echo 'DB_POOL_SIZE=5'
        echo 'DB_MAX_OVERFLOW=10'
        echo 'DB_POOL_RECYCLE=1800'
        echo 'RUN_MIGRATIONS=true'
        echo 'SEED_ON_STARTUP=true'
        echo 'PROXY_HEADERS=false'
        echo 'FORWARDED_ALLOW_IPS=127.0.0.1'
    } >"${env_file}"
    chown root:root "${env_file}"
    chmod 0600 "${env_file}"
    echo "Usuário inicial: admin"
    echo "Senha inicial: ${admin_password}"
    echo "Guarde a senha e altere-a no primeiro login. Ela não será exibida novamente."
else
    [[ "$(stat -c '%a' "${env_file}")" == "600" ]] || { echo "Modo inválido em ${env_file}" >&2; exit 1; }
    [[ "$(stat -c '%U:%G' "${env_file}")" == "root:root" ]] || { echo "Proprietário inválido em ${env_file}" >&2; exit 1; }
    echo "Ambiente existente preservado."
fi

if id github-runner-calcula-salario >/dev/null 2>&1; then
    sudoers_file=/etc/sudoers.d/calcula-salario-runner
    printf '%s\n' 'github-runner-calcula-salario ALL=(root) NOPASSWD: /usr/local/sbin/calcula-salario-deploy *' >"${sudoers_file}"
    chmod 0440 "${sudoers_file}"
    visudo -cf "${sudoers_file}"
fi

echo "Bootstrap instalado. Nenhum container ou volume foi criado por este comando."
