#!/usr/bin/env python3
"""Validate every dashboard PromQL expression against live Prometheus."""

import argparse
import json
import math
import pathlib
import re
import subprocess
import sys
import time
import urllib.parse


IP_PATTERN = re.compile(r"(?<![0-9.])(?:\d{1,3}\.){3}\d{1,3}(?![0-9.])")
STALE_PATTERN = re.compile(r"\b(?:kubernetes_io_hostname|pod_name|container_name)\b")


def query(kubeconfig: str, namespace: str, service: str, expression: str) -> dict:
    encoded = urllib.parse.urlencode({"query": expression})
    path = (
        f"/api/v1/namespaces/{namespace}/services/"
        f"http:{service}:9090/proxy/api/v1/query?{encoded}"
    )
    last_error = "kubectl API proxy failed"
    for attempt in range(1, 6):
        try:
            completed = subprocess.run(
                ["kubectl", "--request-timeout=30s", "--kubeconfig", kubeconfig,
                 "get", "--raw", path],
                check=False,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=35,
            )
            if completed.returncode == 0:
                return json.loads(completed.stdout)
            last_error = completed.stderr.strip() or last_error
        except subprocess.TimeoutExpired:
            last_error = "kubectl API proxy timed out"
        if attempt < 5:
            time.sleep(1)
    raise RuntimeError(last_error)


def samples(payload: dict) -> list[float]:
    data = payload.get("data", {})
    result_type = data.get("resultType")
    result = data.get("result", [])
    raw_values = []
    if result_type == "vector":
        raw_values = [entry["value"][1] for entry in result]
    elif result_type == "matrix":
        raw_values = [value[1] for entry in result for value in entry.get("values", [])]
    elif result_type in {"scalar", "string"} and result:
        raw_values = [result[1]]
    return [float(value) for value in raw_values]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kubeconfig", required=True)
    parser.add_argument("--dashboard-dir", required=True)
    parser.add_argument("--namespace", default="monitoring")
    parser.add_argument("--service", required=True)
    args = parser.parse_args()

    dashboards = sorted(pathlib.Path(args.dashboard_dir).glob("*.json"))
    report = {
        "dashboards": len(dashboards),
        "expressions": 0,
        "valid": 0,
        "useful_data": 0,
        "legitimate_zero": 0,
        "empty": 0,
        "errors": 0,
        "nan_inf": 0,
        "hard_coded_ips": 0,
        "stale_labels": 0,
        "failures": [],
    }

    for path in dashboards:
        dashboard = json.loads(path.read_text(encoding="utf-8"))
        for panel in dashboard.get("panels", []):
            for target in panel.get("targets", []):
                expression = target.get("expr")
                if not expression:
                    continue
                report["expressions"] += 1
                identity = f"{dashboard.get('title')} :: {panel.get('title')}"
                if IP_PATTERN.search(expression):
                    report["hard_coded_ips"] += 1
                    report["failures"].append(f"hard-coded IP: {identity}")
                if STALE_PATTERN.search(expression):
                    report["stale_labels"] += 1
                    report["failures"].append(f"stale label: {identity}")
                try:
                    payload = query(
                        args.kubeconfig, args.namespace, args.service, expression
                    )
                    if payload.get("status") != "success":
                        raise RuntimeError(payload.get("error", "Prometheus query failed"))
                    values = samples(payload)
                    if not values:
                        report["empty"] += 1
                        report["failures"].append(f"empty: {identity}")
                        continue
                    if any(math.isnan(value) or math.isinf(value) for value in values):
                        report["nan_inf"] += 1
                        report["failures"].append(f"NaN/Inf: {identity}")
                        continue
                    report["valid"] += 1
                    if any(value != 0 for value in values):
                        report["useful_data"] += 1
                    else:
                        report["legitimate_zero"] += 1
                except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
                    report["errors"] += 1
                    report["failures"].append(f"error: {identity}: {exc}")

    print(json.dumps(report, indent=2, sort_keys=True))
    failed = any(
        report[key]
        for key in ("empty", "errors", "nan_inf", "hard_coded_ips", "stale_labels")
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
