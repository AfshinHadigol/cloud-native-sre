#!/usr/bin/env python3
"""Static acceptance checks for the tracked PostgreSQL platform sources."""

import argparse
import json
import pathlib
import re
import sys

import yaml


SQL_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
SECRET_NAME = re.compile(r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$")
REQUIRED_ALERTS = {
    "CloudNativePGClusterNotHealthy", "CloudNativePGNoPrimary",
    "CloudNativePGInstanceDown", "CloudNativePGInsufficientReplicas",
    "CloudNativePGReplicationLagHigh",
    "CloudNativePGSynchronousReplicaUnavailable", "PostgreSQLConnectionsHigh",
    "PostgreSQLDeadlocksDetected", "PostgreSQLStorageAlmostFull",
    "PostgreSQLWALRetentionHigh", "CloudNativePGOperatorReconcileErrors",
}
HISTORICAL_PHRASES = (
    "older environment", "previous source", "previous cluster", "migration history",
    "destroy history", "retired address", "next phase", "future phase",
    "implementation chronology", "temporary task boundary",
)


def fail(message: str) -> None:
    raise ValueError(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    root = pathlib.Path(args.root)

    catalog = yaml.safe_load((root / "platform/postgresql/databases/stage.yml").read_text())
    databases = catalog.get("postgresql_databases", [])
    if not databases:
        fail("database catalog is empty")
    names, roles, secrets = [], [], []
    for database in databases:
        names.append(database["name"])
        for key in ("name", "owner_role", "migration_role", "runtime_role", "schema"):
            if not SQL_IDENTIFIER.fullmatch(database[key]):
                fail(f"invalid SQL identifier: {key}")
        for key in ("owner_role", "migration_role", "runtime_role"):
            roles.append(database[key])
        for key in ("owner_secret_name", "migration_secret_name", "runtime_secret_name"):
            if not SECRET_NAME.fullmatch(database[key]):
                fail(f"invalid Secret name: {key}")
            secrets.append(database[key])
        if database["connection"] != {
            "service": "stage-postgresql-rw", "port": 5432, "sslmode": "require"
        }:
            fail("connection contract is not internal rw:5432 with required TLS")
        if set(database["runtime_privileges"]) != {"SELECT", "INSERT", "UPDATE", "DELETE"}:
            fail("runtime privilege contract differs")
    for label, values in (("database", names), ("role", roles), ("Secret", secrets)):
        if len(values) != len(set(values)):
            fail(f"duplicate {label}")

    dashboards = list((root / "platform/postgresql/dashboards").glob("*.json"))
    if len(dashboards) != 2:
        fail("exactly two dashboards are required")
    expressions = 0
    for path in dashboards:
        dashboard = json.loads(path.read_text())
        if "/" in dashboard["title"]:
            fail("dashboard title simulates a hierarchy")
        for panel in dashboard.get("panels", []):
            expressions += sum(1 for target in panel.get("targets", []) if target.get("expr"))
    if expressions < 20:
        fail("dashboard PromQL coverage is incomplete")

    rule = yaml.safe_load((root / "platform/postgresql/alerts/postgresql-rules.yml").read_text())
    alerts = {entry["alert"] for group in rule["spec"]["groups"] for entry in group["rules"]}
    if alerts != REQUIRED_ALERTS:
        fail("alert catalog differs from the required eleven alerts")
    for group in rule["spec"]["groups"]:
        for entry in group["rules"]:
            labels = entry.get("labels", {})
            annotations = entry.get("annotations", {})
            if labels.get("team") != "sre" or labels.get("environment") != "stage":
                fail(f"alert labels incomplete: {entry['alert']}")
            for key in ("summary", "description", "runbook_url", "dashboard_url", "panel"):
                if not annotations.get(key):
                    fail(f"alert annotation missing: {entry['alert']}:{key}")

    cluster_template = (root / "ansible/roles/postgresql_cluster/templates/postgresql-platform.yaml.j2").read_text()
    if "type: NodePort" in cluster_template or "type: LoadBalancer" in cluster_template:
        fail("public PostgreSQL Service type found")
    if re.search(r"(?:ansible_host|nodeName|hostIP):\s*(?:\d{1,3}\.){3}\d{1,3}", cluster_template):
        fail("hard-coded placement IP found")
    if "podAntiAffinityType: required" not in cluster_template:
        fail("required anti-affinity is absent")
    if "enableSuperuserAccess: false" not in cluster_template:
        fail("superuser access is not disabled")

    for path in [root / "README.md", root / "ansible/README.md", root / "platform/postgresql/README.md", root / "docs/04-postgresql.md"]:
        if not path.exists():
            continue
        lower = path.read_text().lower()
        for phrase in HISTORICAL_PHRASES:
            if phrase in lower:
                fail(f"historical language in {path.relative_to(root)}: {phrase}")

    print(json.dumps({
        "catalog_databases": len(databases), "roles": len(roles), "secrets": len(secrets),
        "dashboards": len(dashboards), "dashboard_expressions": expressions,
        "alerts": len(alerts), "public_postgresql_services": 0,
        "hard_coded_placement_ips": 0, "status": "valid",
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, TypeError, ValueError, yaml.YAMLError, json.JSONDecodeError) as exc:
        print(f"static validation failed: {exc}", file=sys.stderr)
        sys.exit(1)
