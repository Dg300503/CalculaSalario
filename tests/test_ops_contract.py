from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"


def test_version_file_matches_application_version():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    package = (ROOT / "app" / "__init__.py").read_text(encoding="utf-8")

    assert f'__version__ = "{version}"' in package


def test_production_compose_uses_versioned_image_and_named_volume():
    compose_path = ROOT / "compose.production.yaml"
    content = compose_path.read_text(encoding="utf-8")
    payload = yaml.safe_load(content)

    app = payload["services"]["app"]
    assert "build" not in app
    assert app["image"] == (
        "calcula-salario:"
        "${CALCULA_SALARIO_IMAGE_TAG:?CALCULA_SALARIO_IMAGE_TAG não definida}"
    )
    assert app["ports"] == [
        "${CALCULA_SALARIO_BIND_IP:-192.168.100.15}:${APP_PORT:-5181}:8000"
    ]
    assert payload["volumes"]["postgres_data"]["name"] == (
        "calcula_salario_postgres_data"
    )


def test_operational_scripts_never_remove_docker_volumes():
    forbidden = ("docker volume rm", "docker volume prune", "compose down -v")
    scripts = [path for path in OPS.rglob("*") if path.is_file()]
    assert scripts

    for path in scripts:
        content = path.read_text(encoding="utf-8").lower()
        for command in forbidden:
            assert command not in content, f"{command!r} encontrado em {path}"


def test_restore_and_deploy_enforce_their_contracts():
    restore = (OPS / "calcula-salario-restore").read_text(encoding="utf-8")
    deploy = (OPS / "calcula-salario-deploy").read_text(encoding="utf-8")
    common = (OPS / "lib" / "common.sh").read_text(encoding="utf-8")

    assert '--confirm-restore"' in restore
    assert "validate_version" in deploy
    assert "validate_sha" in deploy
    assert "merge-base --is-ancestor" in deploy
    assert "org.opencontainers.image.revision" in deploy
    assert "flock -n" in common
    assert "calcula-salario-maintenance.lock" in common


def test_production_job_has_no_checkout_or_external_action():
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    deploy_job = workflow.split("\n  deploy:\n", maxsplit=1)[1]

    assert "uses:" not in deploy_job
    assert "actions/checkout" not in deploy_job
    assert (
        'run: sudo /usr/local/sbin/calcula-salario-deploy "$VERSION" "$COMMIT_SHA"'
        in deploy_job
    )


def test_external_backup_export_never_exposes_plain_backup():
    exporter = (OPS / "calcula-salario-export-backup").read_text(encoding="utf-8")
    copier = (OPS / "copy-encrypted-backup.ps1").read_text(encoding="utf-8")

    assert "*.backup.age" in exporter
    assert 'export_group="nauter"' in exporter
    assert "*.backup.age" in copier
    assert "Get-FileHash" in copier
    assert "*.backup'" not in copier


def test_runner_installer_resumes_registration_and_starts_from_runner_root():
    installer = (OPS / "install-runner.sh").read_text(encoding="utf-8")

    assert '[[ ! -f "${RUNNER_HOME}/.runner" ]]' in installer
    assert 'cd "${RUNNER_HOME}"' in installer
    assert "[[ ! -f .service ]]" in installer
    assert installer.index("./svc.sh start") < installer.index("sudoers_file=")
