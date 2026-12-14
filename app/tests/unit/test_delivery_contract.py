from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit


def load_renderer() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "deploy" / "scripts" / "render-runtime-values.py"
    specification = importlib.util.spec_from_file_location("render_runtime_values", path)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


@pytest.fixture
def renderer() -> ModuleType:
    return load_renderer()


@pytest.fixture
def runtime_environment(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    values = {
        "APP_NAME": "ip-country-api",
        "APP_REPLICA_COUNT": "2",
        "APP_CONTAINER_PORT": "8080",
        "APP_SERVICE_PORT": "80",
        "APP_SERVICE_TYPE": "ClusterIP",
        "APP_NODE_PORT": "",
        "IMAGE_PULL_SECRET": "registry-pull",
        "RUNTIME_DATABASE_SECRET": "ip-country-database",
        "MIGRATION_DATABASE_SECRET": "ip-country-database-migration",
        "IMAGE_REPOSITORY": "registry.example/portfolio/ip-country-api",
        "IMAGE_DIGEST": f"sha256:{'a' * 64}",
        "RELEASE_TAG": "prod-7.19.2026",
        "SOURCE_COMMIT": "b" * 40,
        "PIPELINE_ID": "42",
        "GEOIP_PROVIDER": "ipinfo",
        "IPINFO_TOKEN": "provider-placeholder",
        "TRUSTED_HOSTS": "localhost,127.0.0.1,service.namespace.svc,node.example.test",
        "APP_MONITORING_ENABLED": "false",
        "APP_METRICS_PATH": "/metrics",
        "APP_METRICS_INTERVAL": "30s",
        "APP_PROMETHEUS_RULE_ENABLED": "false",
        "APP_DASHBOARD_ENABLED": "false",
        "GRAFANA_FOLDER": "Applications",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


def test_runtime_values_positive_and_mode_0600(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "private" / "runtime-values.json"
    monkeypatch.setattr(sys, "argv", ["render-runtime-values.py", os.fspath(output)])

    assert renderer.main() == 0
    assert output.stat().st_mode & 0o777 == 0o600
    values = json.loads(output.read_text(encoding="utf-8"))
    assert values["image"]["digest"] == runtime_environment["IMAGE_DIGEST"]
    assert values["image"]["tag"] == runtime_environment["RELEASE_TAG"]
    assert values["serviceAccount"] == {
        "create": True,
        "name": "",
        "automountServiceAccountToken": False,
    }
    assert values["imagePullSecrets"] == ["registry-pull"]
    assert values["envFrom"] == {"existingSecrets": ["ip-country-database"]}
    assert values["migration"] == {
        "enabled": True,
        "command": ["alembic", "upgrade", "head"],
        "envFrom": {"existingSecrets": ["ip-country-database-migration"]},
    }
    assert values["runtimeSecret"]["name"] == "ip-country-api-configuration"
    assert values["runtimeSecret"]["stringData"] == {
        "GEOIP_PROVIDER": "ipinfo",
        "IPINFO_TOKEN": "provider-placeholder",
        "TRUSTED_HOSTS": runtime_environment["TRUSTED_HOSTS"],
    }
    assert "DATABASE_URL" not in values["runtimeSecret"]["stringData"]
    assert values["probes"] == {
        "liveness": {
            "enabled": True,
            "path": "/health/live",
            "httpHeaders": [{"name": "Host", "value": "localhost"}],
        },
        "readiness": {
            "enabled": True,
            "path": "/health/ready",
            "httpHeaders": [{"name": "Host", "value": "localhost"}],
        },
    }
    assert values["monitoring"]["enabled"] is False


@pytest.mark.parametrize(
    "missing",
    [
        "RUNTIME_DATABASE_SECRET",
        "MIGRATION_DATABASE_SECRET",
        "IMAGE_DIGEST",
        "APP_METRICS_PATH",
        "TRUSTED_HOSTS",
    ],
)
def test_required_runtime_variable_is_rejected(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
) -> None:
    monkeypatch.delenv(missing)
    with pytest.raises(ValueError, match=missing):
        renderer.build_values()


@pytest.mark.parametrize("service_type", ["ClusterIP", "LoadBalancer"])
def test_non_nodeport_service_requires_empty_node_port(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    service_type: str,
) -> None:
    monkeypatch.setenv("APP_SERVICE_TYPE", service_type)
    assert renderer.build_values()["service"]["nodePort"] is None
    monkeypatch.setenv("APP_NODE_PORT", "32080")
    with pytest.raises(ValueError, match="must be empty"):
        renderer.build_values()


def test_nodeport_service_validates_range(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_SERVICE_TYPE", "NodePort")
    monkeypatch.setenv("APP_NODE_PORT", "32080")
    assert renderer.build_values()["service"]["nodePort"] == 32080
    monkeypatch.setenv("APP_NODE_PORT", "80")
    with pytest.raises(ValueError, match="between 30000 and 32767"):
        renderer.build_values()


def test_runtime_and_migration_database_secrets_must_be_distinct(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MIGRATION_DATABASE_SECRET", runtime_environment["RUNTIME_DATABASE_SECRET"])
    with pytest.raises(ValueError, match="must be distinct"):
        renderer.build_values()


def test_deployment_verifier_compares_hook_secret_names_exactly() -> None:
    verifier = (
        Path(__file__).resolve().parents[2] / "deploy" / "scripts" / "verify-deployment.sh"
    ).read_text()

    assert 'grep -Fxq "$MIGRATION_DATABASE_SECRET" <<<"$hook_names"' in verifier
    assert 'grep -Fxq "$RUNTIME_DATABASE_SECRET" <<<"$hook_names"' in verifier
    assert 'grep -Fq "name: $RUNTIME_DATABASE_SECRET"' not in verifier


def test_deployment_verifier_honors_stage_wildcard_host_contract() -> None:
    verifier = (
        Path(__file__).resolve().parents[2] / "deploy" / "scripts" / "verify-deployment.sh"
    ).read_text()

    assert '[[ "$TRUSTED_HOSTS" == "*" ]] && expected_untrusted_status=200' in verifier
    assert '"$untrusted_status" == "$expected_untrusted_status"' in verifier


def test_deployment_verifier_treats_ingress_listing_as_optional_rbac() -> None:
    verifier = (
        Path(__file__).resolve().parents[2] / "deploy" / "scripts" / "verify-deployment.sh"
    ).read_text()

    assert "kubectl auth can-i list ingresses.networking.k8s.io" in verifier


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("localhost,,service", "empty entries"),
        ("localhost,*", "only configured entry"),
        ("node.example.test:30080", "must not include ports"),
    ],
)
def test_runtime_values_reject_invalid_trusted_hosts(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    value: str,
    message: str,
) -> None:
    monkeypatch.setenv("TRUSTED_HOSTS", value)

    with pytest.raises(ValueError, match=message):
        renderer.build_values()


def test_runtime_values_accept_stage_wildcard_trusted_hosts(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRUSTED_HOSTS", "*")
    values = renderer.build_values()
    assert values["runtimeSecret"]["stringData"]["TRUSTED_HOSTS"] == "*"


@pytest.mark.parametrize(
    ("variable", "section", "source_key", "expected_count"),
    [
        ("APP_PROMETHEUS_RULE_ENABLED", "prometheusRule", "groups", 1),
    ],
)
def test_monitoring_source_toggle_embeds_application_sources(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    section: str,
    source_key: str,
    expected_count: int,
) -> None:
    monkeypatch.setenv(variable, "true")
    values = renderer.build_values()
    assert values["monitoring"]["enabled"] is True
    assert values["monitoring"][section]["enabled"] is True
    assert len(values["monitoring"][section][source_key]) == expected_count


def test_dashboard_toggle_embeds_the_single_stable_dashboard(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_DASHBOARD_ENABLED", "true")
    values = renderer.build_values()
    dashboard = json.loads(values["monitoring"]["dashboard"]["json"])
    assert values["monitoring"]["enabled"] is True
    assert dashboard["uid"] == "ip-country-api-overview"
    assert dashboard["title"] == "IP Country API — Application Overview"


def test_service_monitor_toggle_sets_scrape_contract(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_MONITORING_ENABLED", "true")
    values = renderer.build_values()
    service_monitor = values["monitoring"]["serviceMonitor"]
    assert service_monitor == {
        "enabled": True,
        "path": "/metrics",
        "port": "http",
        "interval": "30s",
        "scrapeTimeout": "10s",
    }


@pytest.mark.parametrize(
    ("variable", "value", "message"),
    [
        ("APP_MONITORING_ENABLED", "yes", "must be true or false"),
        ("APP_METRICS_PATH", "metrics", "absolute path"),
        ("APP_REPLICA_COUNT", "0", "between 1 and 100"),
        ("IMAGE_DIGEST", "sha256:short", "sha256 digest"),
        ("RELEASE_TAG", "prod-7.21.2026-2400", "prod-M.D.YYYY"),
    ],
)
def test_runtime_values_reject_invalid_contract_inputs(
    renderer: ModuleType,
    runtime_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    value: str,
    message: str,
) -> None:
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValueError, match=message):
        renderer.build_values()
