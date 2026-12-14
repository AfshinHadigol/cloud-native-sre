#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

import yaml


def load(path):
    return [item for item in yaml.safe_load_all(Path(path).read_text()) if item]


clusterip, nodeport, existing, disabled, monitoring, combined, runtime_migration = map(load, sys.argv[1:])

documents_by_name = {
    "clusterip": clusterip,
    "nodeport": nodeport,
    "existing": existing,
    "disabled": disabled,
    "monitoring": monitoring,
    "combined": combined,
    "runtime_migration": runtime_migration,
}

for (name, documents), rendered_path in zip(documents_by_name.items(), sys.argv[1:], strict=True):
    identities = [(doc["kind"], doc["metadata"]["name"]) for doc in documents]
    assert len(identities) == len(set(identities)), f"duplicate resource in {name}"
    raw = Path(rendered_path).read_text()
    assert not re.search(r"(?:37\.32|95\.38|185\.231)\.\d+\.\d+", raw), f"public IP in {name}"

def one(documents, kind):
    matches = [doc for doc in documents if doc["kind"] == kind]
    assert len(matches) == 1, (kind, len(matches))
    return matches[0]

for documents in (clusterip, nodeport, existing, disabled, monitoring, combined, runtime_migration):
    deployment = one(documents, "Deployment")
    pod = deployment["spec"]["template"]["spec"]
    container = pod["containers"][0]
    assert re.search(r"@sha256:[0-9a-f]{64}$", container["image"])
    assert ":latest" not in container["image"]
    assert pod["automountServiceAccountToken"] is False
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert pod["securityContext"]["seccompProfile"]["type"] == "RuntimeDefault"
    assert container["securityContext"]["allowPrivilegeEscalation"] is False
    assert container["securityContext"]["readOnlyRootFilesystem"] is True
    assert container["securityContext"]["capabilities"]["drop"] == ["ALL"]

assert one(clusterip, "Service")["spec"]["type"] == "ClusterIP"
clusterip_container = one(clusterip, "Deployment")["spec"]["template"]["spec"]["containers"][0]
for probe_name in ("livenessProbe", "readinessProbe"):
    probe = clusterip_container[probe_name]["httpGet"]
    assert probe["port"] == "http"
    assert probe["httpHeaders"] == [{"name": "Host", "value": "localhost"}]
assert clusterip_container["livenessProbe"]["httpGet"]["path"] == "/health/live"
assert clusterip_container["readinessProbe"]["httpGet"]["path"] == "/health/ready"
configuration_secret = one(clusterip, "Secret")
assert configuration_secret["metadata"]["name"] == "contract-test-config"
assert configuration_secret["stringData"] == {"GEOIP_PROVIDER": "test-provider"}
nodeport_service = one(nodeport, "Service")
assert nodeport_service["spec"]["type"] == "NodePort"
assert nodeport_service["spec"]["ports"][0] == {"name": "http", "port": 80, "targetPort": 8080, "protocol": "TCP", "nodePort": 30080}

assert not {"ServiceMonitor", "PrometheusRule"}.intersection({doc["kind"] for doc in disabled})
assert not any(doc["kind"] == "ConfigMap" and doc["metadata"]["name"].endswith("dashboard") for doc in disabled)

service = one(combined, "Service")
service_monitor = one(combined, "ServiceMonitor")
assert service_monitor["spec"]["selector"]["matchLabels"] == service["spec"]["selector"]
assert service_monitor["spec"]["endpoints"][0]["port"] == "http"
assert service_monitor["spec"]["endpoints"][0]["path"] == "/metrics"
assert one(combined, "PrometheusRule")["spec"]["groups"]
dashboard = [doc for doc in combined if doc["kind"] == "ConfigMap" and doc["metadata"]["name"].endswith("dashboard")][0]
assert dashboard["metadata"]["labels"]["grafana_dashboard"] == "1"
assert dashboard["metadata"]["annotations"]["grafana_folder"] == "08 — Applications"
json.loads(dashboard["data"]["dashboard.json"])

deployment = one(combined, "Deployment")
runtime_refs = [entry["secretRef"]["name"] for entry in deployment["spec"]["template"]["spec"]["containers"][0]["envFrom"]]
migration = one(combined, "Job")
migration_refs = [entry["secretRef"]["name"] for entry in migration["spec"]["template"]["spec"]["containers"][0]["envFrom"]]
assert runtime_refs == ["ip-country-database"]
assert migration_refs == ["ip-country-database-migration"]
assert set(runtime_refs).isdisjoint(migration_refs)
assert deployment["spec"]["template"]["spec"]["serviceAccountName"] != "default"
assert migration["spec"]["template"]["spec"]["serviceAccountName"] == "default"
assert migration["spec"]["template"]["spec"]["automountServiceAccountToken"] is False
assert not any(doc["kind"] == "Secret" for doc in combined)

runtime_migration_deployment = one(runtime_migration, "Deployment")
runtime_migration_job = one(runtime_migration, "Job")
runtime_migration_refs = [
    entry["secretRef"]["name"]
    for entry in runtime_migration_deployment["spec"]["template"]["spec"]["containers"][0]["envFrom"]
]
migration_only_refs = [
    entry["secretRef"]["name"]
    for entry in runtime_migration_job["spec"]["template"]["spec"]["containers"][0]["envFrom"]
]
assert runtime_migration_refs == ["contract-test-config", "ip-country-database"]
assert migration_only_refs == ["ip-country-database-migration"]
assert set(runtime_migration_refs).isdisjoint(migration_only_refs)
print(json.dumps({"renders": 7, "combined_resources": len(combined), "status": "valid"}, sort_keys=True))
