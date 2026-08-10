#!/usr/bin/env bash
set -Eeuo pipefail

[[ "${EUID}" -eq 0 ]] || { echo "Execute com sudo." >&2; exit 1; }
[[ $# -eq 0 ]] || { echo "Uso: sudo bash ops/install-runner.sh" >&2; exit 1; }

readonly RUNNER_USER="github-runner-calcula-salario"
readonly RUNNER_HOME="/opt/actions-runner-calcula-salario"
readonly RUNNER_VERSION="2.336.0"
readonly RUNNER_ARCHIVE="actions-runner-linux-x64-${RUNNER_VERSION}.tar.gz"
readonly RUNNER_URL="https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/${RUNNER_ARCHIVE}"
readonly RUNNER_SHA256="04cf0be1aff4c3ec3554466c39124ca250e3effd8873bb7e8d68535aa9505d5d"
readonly REPOSITORY_URL="https://github.com/Dg300503/CalculaSalario"

for command_name in curl sha256sum tar runuser useradd visudo; do
    command -v "${command_name}" >/dev/null 2>&1 || { echo "Comando ausente: ${command_name}" >&2; exit 1; }
done

if ! id "${RUNNER_USER}" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "${RUNNER_HOME}" --shell /bin/bash "${RUNNER_USER}"
fi
if id -nG "${RUNNER_USER}" | tr ' ' '\n' | grep -qx docker; then
    echo "O runner não pode pertencer ao grupo docker." >&2
    exit 1
fi

install -d -m 0750 -o "${RUNNER_USER}" -g "${RUNNER_USER}" "${RUNNER_HOME}"
archive_path=""
cleanup() {
    if [[ -n "${archive_path}" ]]; then
        rm -f "${archive_path}"
    fi
    unset registration_token
}
trap cleanup EXIT

if [[ ! -f "${RUNNER_HOME}/.runner" ]]; then
    archive_path="$(mktemp /tmp/calcula-salario-runner.XXXXXX.tar.gz)"
    curl --fail --location --proto '=https' --tlsv1.2 --output "${archive_path}" "${RUNNER_URL}"
    printf '%s  %s\n' "${RUNNER_SHA256}" "${archive_path}" | sha256sum --check --status \
        || { echo "Checksum do runner inválido." >&2; exit 1; }
    tar --extract --gzip --file "${archive_path}" --directory "${RUNNER_HOME}"
    chown -R "${RUNNER_USER}:${RUNNER_USER}" "${RUNNER_HOME}"

    if [[ -x "${RUNNER_HOME}/bin/installdependencies.sh" ]]; then
        "${RUNNER_HOME}/bin/installdependencies.sh"
    fi

    read -r -s -p "Cole o token temporário de registro do runner: " registration_token
    printf '\n'
    [[ -n "${registration_token}" ]] || { echo "Token vazio." >&2; exit 1; }
    runuser -u "${RUNNER_USER}" -- "${RUNNER_HOME}/config.sh" \
        --unattended \
        --replace \
        --url "${REPOSITORY_URL}" \
        --token "${registration_token}" \
        --name "srvinfra-calcula-salario" \
        --labels "centrasa-prod" \
        --work "_work"
    unset registration_token
else
    echo "Registro existente do runner preservado."
fi

(
    cd "${RUNNER_HOME}"
    if [[ ! -f .service ]]; then
        ./svc.sh install "${RUNNER_USER}"
    fi
    ./svc.sh start
)

sudoers_file=/etc/sudoers.d/calcula-salario-runner
printf '%s\n' "${RUNNER_USER} ALL=(root) NOPASSWD: /usr/local/sbin/calcula-salario-deploy *" >"${sudoers_file}"
chmod 0440 "${sudoers_file}"
visudo -cf "${sudoers_file}"

echo "Runner instalado. Confirme no GitHub as labels self-hosted, linux, x64 e centrasa-prod."
