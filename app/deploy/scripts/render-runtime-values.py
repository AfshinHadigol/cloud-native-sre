#!/usr/bin/env python3
"""Render secret-bearing generic Helm values without logging their contents."""

from __future__ import annotations

import argparse
import json
import os
import re
from ipaddress import ip_address
from pathlib import Path

MONITORING_ROOT = Path(__file__).resolve().parents[1] / "monitoring"
RELEASE_TAG_PATTERN = re.compile(
    r"^prod-(0?[1-9]|1[0-2])\."
    r"(0?[1-9]|[12][0-9]|3[01])\."
    r"[0-9]{4}(-([01][0-9]|2[0-3])[0-5][0-9])?$"
)
IMAGE_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
METRICS_PATH_PATTERN = re.compile(r"^/[A-Za-z0-9._~/-]*$")
INTERVAL_PATTERN = re.compile(r"^[1-9][0-9]*(?:ms|s|m|h)$")
DNS_LABEL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def required(name: str) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        raise ValueError(f"required environment variable {name} is missing")
    return value.strip()


def integer(name: str, minimum: int, maximum: int) -> int:
    raw = required(name)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def boolean(name: str) -> bool:
    raw = required(name)
    if raw not in {"true", "false"}:
        raise ValueError(f"{name} must be true or false")
    return raw == "true"


def trusted_hosts() -> str:
    raw_entries = required("TRUSTED_HOSTS").split(",")
    if any(not entry.strip() for entry in raw_entries):
        raise ValueError("TRUSTED_HOSTS must not contain empty entries")
    if len(raw_entries) == 1 and raw_entries[0].strip() == "*":
        return "*"
    normalized: list[str] = []
    for raw_entry in raw_entries:
        host = raw_entry.strip().lower()
        if "*" in host:
            raise ValueError("TRUSTED_HOSTS wildcard must be the only configured entry")
        try:
            host = str(ip_address(host))
        except ValueError:
            host = host.rstrip(".")
            if not host or ":" in host:
                raise ValueError("TRUSTED_HOSTS entries must not include ports") from None
            if len(host) > 253 or any(
                not DNS_LABEL_PATTERN.fullmatch(label) for label in host.split(".")
            ):
                raise ValueError("TRUSTED_HOSTS contains an invalid hostname") from None
        if host not in normalized:
            normalized.append(host)
    return ",".join(normalized)


def prometheus_rule_groups() -> list[object]:
    paths = sorted((MONITORING_ROOT / "prometheus-rules").glob("*.json"))
    if not paths:
        raise ValueError("no Prometheus rule source files found")
    groups: list[object] = []
    for path in paths:
        document = json.loads(path.read_text(encoding="utf-8"))
        source_groups = document.get("groups")
        if not isinstance(source_groups, list) or not source_groups:
            raise ValueError(f"{path.name} must contain a non-empty groups array")
        groups.extend(source_groups)
    return groups


def dashboard_json() -> str:
    paths = sorted((MONITORING_ROOT / "dashboards").glob("*.json"))
    if len(paths) != 1:
        raise ValueError("exactly one application dashboard source is required")
    text = paths[0].read_text(encoding="utf-8")
    document = json.loads(text)
    if not document.get("uid") or not document.get("title") or not document.get("panels"):
        raise ValueError("application dashboard requires a UID, title, and panels")
    return text


def build_values() -> dict[str, object]:
    service_type = required("APP_SERVICE_TYPE")
    allowed_service_types = {"ClusterIP", "NodePort", "LoadBalancer"}
    if service_type not in allowed_service_types:
        raise ValueError("APP_SERVICE_TYPE must be ClusterIP, NodePort, or LoadBalancer")

    node_port_raw = os.environ.get("APP_NODE_PORT", "").strip()
    if service_type == "NodePort":
        node_port = integer("APP_NODE_PORT", 30000, 32767)
    else:
        if node_port_raw:
            raise ValueError("APP_NODE_PORT must be empty unless APP_SERVICE_TYPE=NodePort")
        node_port = None

    app_name = required("APP_NAME")
    if not DNS_LABEL_PATTERN.fullmatch(app_name):
        raise ValueError("APP_NAME must be a valid DNS label")

    image_repository = required("IMAGE_REPOSITORY")
    if "@" in image_repository:
        raise ValueError("IMAGE_REPOSITORY must not contain a digest")
    image_digest = required("IMAGE_DIGEST")
    if not IMAGE_DIGEST_PATTERN.fullmatch(image_digest):
        raise ValueError("IMAGE_DIGEST must be a sha256 digest")

    release_tag = required("RELEASE_TAG")
    if not RELEASE_TAG_PATTERN.fullmatch(release_tag):
        raise ValueError("RELEASE_TAG does not match prod-M.D.YYYY[-HHMM]")

    source_commit = required("SOURCE_COMMIT")
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("SOURCE_COMMIT must be a full Git commit SHA")

    pipeline_id = required("PIPELINE_ID")
    if not pipeline_id.isdigit():
        raise ValueError("PIPELINE_ID must be an integer")

    metrics_path = required("APP_METRICS_PATH")
    if not METRICS_PATH_PATTERN.fullmatch(metrics_path):
        raise ValueError("APP_METRICS_PATH must be an absolute path without query or fragment")
    metrics_interval = required("APP_METRICS_INTERVAL")
    if not INTERVAL_PATTERN.fullmatch(metrics_interval):
        raise ValueError("APP_METRICS_INTERVAL must be a positive Prometheus duration")

    service_monitor_enabled = boolean("APP_MONITORING_ENABLED")
    prometheus_rule_enabled = boolean("APP_PROMETHEUS_RULE_ENABLED")
    dashboard_enabled = boolean("APP_DASHBOARD_ENABLED")
    grafana_folder = required("GRAFANA_FOLDER")
    if any(character in grafana_folder for character in "\r\n"):
        raise ValueError("GRAFANA_FOLDER must be a single line")

    rule_groups = prometheus_rule_groups() if prometheus_rule_enabled else []
    rendered_dashboard = dashboard_json() if dashboard_enabled else ""
    container_port = integer("APP_CONTAINER_PORT", 1, 65535)

    runtime_database_secret = required("RUNTIME_DATABASE_SECRET")
    migration_database_secret = required("MIGRATION_DATABASE_SECRET")
    if runtime_database_secret == migration_database_secret:
        raise ValueError("runtime and migration database Secrets must be distinct")
    for name, value in (
        ("RUNTIME_DATABASE_SECRET", runtime_database_secret),
        ("MIGRATION_DATABASE_SECRET", migration_database_secret),
    ):
        if not DNS_LABEL_PATTERN.fullmatch(value):
            raise ValueError(f"{name} must be a valid Kubernetes Secret name")

    return {
        "application": {"name": app_name},
        "image": {
            "repository": image_repository,
            "digest": image_digest,
            "tag": release_tag,
            "pullPolicy": "IfNotPresent",
        },
        "replicaCount": integer("APP_REPLICA_COUNT", 1, 100),
        "container": {"port": container_port},
        "service": {
            "type": service_type,
            "port": integer("APP_SERVICE_PORT", 1, 65535),
            "targetPort": container_port,
            "nodePort": node_port,
        },
        "imagePullSecrets": [required("IMAGE_PULL_SECRET")],
        "runtimeSecret": {
            "create": True,
            "name": f"{app_name}-configuration",
            "stringData": {
                "GEOIP_PROVIDER": required("GEOIP_PROVIDER"),
                "IPINFO_TOKEN": required("IPINFO_TOKEN"),
                "TRUSTED_HOSTS": trusted_hosts(),
            },
        },
        "envFrom": {"existingSecrets": [runtime_database_secret]},
        "migration": {
            "enabled": True,
            "command": ["alembic", "upgrade", "head"],
            "envFrom": {"existingSecrets": [migration_database_secret]},
        },
        "serviceAccount": {
            "create": True,
            "name": "",
            "automountServiceAccountToken": False,
        },
        "probes": {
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
        },
        "securityContext": {
            "runAsNonRoot": True,
            "runAsUser": 10001,
            "runAsGroup": 10001,
            "fsGroup": 10001,
            "readOnlyRootFilesystem": True,
            "allowPrivilegeEscalation": False,
        },
        "monitoring": {
            "enabled": any((service_monitor_enabled, prometheus_rule_enabled, dashboard_enabled)),
            "serviceMonitor": {
                "enabled": service_monitor_enabled,
                "path": metrics_path,
                "port": "http",
                "interval": metrics_interval,
                "scrapeTimeout": "10s",
            },
            "prometheusRule": {
                "enabled": prometheus_rule_enabled,
                "groups": rule_groups,
            },
            "dashboard": {
                "enabled": dashboard_enabled,
                "folder": grafana_folder,
                "json": rendered_dashboard,
            },
        },
        "resources": {},
        "podAntiAffinity": {"enabled": True},
        "deploymentMetadata": {
            "releaseTag": release_tag,
            "sourceCommit": source_commit,
            "pipelineId": pipeline_id,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path, help="caller-selected output path")
    args = parser.parse_args()
    values = build_values()
    args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(values, stream, indent=2)
        stream.write("\n")
    os.chmod(args.output, 0o600)
    print(f"Runtime values written securely to {args.output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as error:
        raise SystemExit(f"runtime values validation failed: {error}") from None
