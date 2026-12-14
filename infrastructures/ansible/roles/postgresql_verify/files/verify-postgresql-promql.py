#!/usr/bin/env python3
"""Evaluate every PostgreSQL dashboard expression through the live Prometheus API."""

import argparse
import json
import math
import pathlib
import subprocess
import sys
import urllib.parse


def query(kubeconfig, namespace, service, expression):
    encoded = urllib.parse.urlencode({"query": expression})
    path = f"/api/v1/namespaces/{namespace}/services/http:{service}:9090/proxy/api/v1/query?{encoded}"
    result = subprocess.run(
        ["kubectl", "--request-timeout=30s", "--kubeconfig", kubeconfig, "get", "--raw", path],
        check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def values(payload):
    data = payload.get("data", {})
    if data.get("resultType") == "vector":
        return [float(item["value"][1]) for item in data.get("result", [])]
    if data.get("resultType") == "scalar":
        return [float(data["result"][1])]
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kubeconfig", required=True)
    parser.add_argument("--dashboard-dir", required=True)
    parser.add_argument("--namespace", default="monitoring")
    parser.add_argument("--service", required=True)
    args = parser.parse_args()
    report = {"dashboards": 0, "expressions": 0, "valid": 0, "useful_data": 0,
              "legitimate_zero": 0, "empty": 0, "errors": 0, "failures": []}
    for path in sorted(pathlib.Path(args.dashboard_dir).glob("*.json")):
        report["dashboards"] += 1
        dashboard = json.loads(path.read_text())
        for panel in dashboard.get("panels", []):
            for target in panel.get("targets", []):
                expression = target.get("expr")
                if not expression:
                    continue
                report["expressions"] += 1
                identity = f"{dashboard['title']} :: {panel['title']}"
                try:
                    payload = query(args.kubeconfig, args.namespace, args.service, expression)
                    if payload.get("status") != "success":
                        raise RuntimeError(payload.get("error", "query failed"))
                    sample_values = values(payload)
                    if not sample_values:
                        report["empty"] += 1
                        report["failures"].append(f"empty: {identity}")
                    elif any(math.isnan(value) or math.isinf(value) for value in sample_values):
                        raise RuntimeError("NaN/Inf")
                    else:
                        report["valid"] += 1
                        key = "useful_data" if any(value != 0 for value in sample_values) else "legitimate_zero"
                        report[key] += 1
                except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
                    report["errors"] += 1
                    report["failures"].append(f"error: {identity}: {exc}")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if report["empty"] or report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
