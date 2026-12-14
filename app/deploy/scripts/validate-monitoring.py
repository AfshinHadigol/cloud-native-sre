#!/usr/bin/env python3
"""Validate application-owned dashboards and Prometheus rule sources."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "monitoring"
BANNED_PLATFORM_METRICS = ("cnpg_", "etcd_", "kube_node_")
REQUIRED_PANEL_TITLES = {
    "Application scrape targets UP",
    "Ready replica ratio",
    "Application HTTP request rate",
    "HTTP 5xx ratio",
    "Application HTTP P95 latency",
    "Application cache hit ratio",
    "Request rate by method, route and status",
    "HTTP errors by route and status",
    "HTTP duration percentiles",
    "Provider and database latency",
    "Successful lookups by source",
    "Cache hits and misses",
    "Cache hit ratio trend",
    "Provider request and error rate",
    "Provider P95 latency",
    "Database operations and errors",
    "Ready application Pods",
    "Application Pod restarts",
    "Application Pod CPU usage",
    "Application Pod working-set memory",
    "Application Pod network throughput",
    "Deployed application release",
}
REQUIRED_ALERTS = {
    "ApplicationTargetDown": ("critical", "2m"),
    "ApplicationReplicasUnavailable": ("critical", "5m"),
    "ApplicationHigh5xxRatio": ("warning", "5m"),
    "ApplicationHighLatency": ("warning", "10m"),
    "ApplicationProviderErrorRatioHigh": ("warning", "5m"),
    "ApplicationDatabaseErrors": ("warning", "5m"),
    "ApplicationCacheHitRatioLow": ("info", "15m"),
}


def validate_dashboards() -> None:
    paths = sorted((ROOT / "dashboards").glob("*.json"))
    if len(paths) != 1:
        raise ValueError("exactly one application dashboard is required")
    for path in paths:
        document = json.loads(path.read_text(encoding="utf-8"))
        if not document.get("uid") or not document.get("title") or not document.get("panels"):
            raise ValueError(f"{path}: dashboard requires a UID, title, and panels")
        text = path.read_text(encoding="utf-8")
        if any(metric in text for metric in BANNED_PLATFORM_METRICS):
            raise ValueError(f"{path}: contains platform-owned metric sources")
        if document.get("uid") != "ip-country-api-overview":
            raise ValueError(f"{path}: stable application dashboard UID is required")
        panels = document["panels"]
        titles = {panel.get("title") for panel in panels}
        if titles != REQUIRED_PANEL_TITLES:
            raise ValueError(f"{path}: application dashboard panel catalog is incomplete")
        for panel in panels:
            grid = panel.get("gridPos", {})
            if not all(isinstance(grid.get(key), int) for key in ("x", "y", "w", "h")):
                raise ValueError(f"{path}: every panel requires an integer grid position")
            if grid["x"] < 0 or grid["w"] <= 0 or grid["x"] + grid["w"] > 24:
                raise ValueError(f"{path}: panel {panel['title']} exceeds the 24-column grid")
            if not panel.get("description"):
                raise ValueError(f"{path}: panel {panel['title']} requires a description")
            defaults = panel.get("fieldConfig", {}).get("defaults", {})
            if not defaults.get("unit") or not isinstance(defaults.get("decimals"), int):
                raise ValueError(f"{path}: panel {panel['title']} requires a unit and precision")
            if panel.get("datasource", {}).get("uid") != "prometheus":
                raise ValueError(
                    f"{path}: panel {panel['title']} requires the Prometheus datasource"
                )
            if panel.get("type") == "timeseries" and grid["w"] < 8:
                raise ValueError(f"{path}: panel {panel['title']} is too narrow for a time series")
            for target in panel.get("targets", []):
                expression = target.get("expr", "")
                if not expression or not target.get("legendFormat"):
                    raise ValueError(f"{path}: panel {panel['title']} requires PromQL and legend")
                if target.get("datasource", {}).get("uid") != "prometheus":
                    raise ValueError(
                        f"{path}: panel {panel['title']} target has the wrong datasource"
                    )
                if re.search(r"\b(?:10|172|192\.168)\.\d+\.\d+\.\d+\b", expression):
                    raise ValueError(f"{path}: Pod or private IP embedded in PromQL")
        for row_y in {panel["gridPos"]["y"] for panel in panels}:
            row = [panel for panel in panels if panel["gridPos"]["y"] == row_y]
            if sum(panel["gridPos"]["w"] for panel in row) != 24:
                raise ValueError(f"{path}: row at y={row_y} does not use all 24 columns")
        for index, panel in enumerate(panels):
            left = panel["gridPos"]
            for other in panels[index + 1 :]:
                right = other["gridPos"]
                overlaps = (
                    left["x"] < right["x"] + right["w"]
                    and right["x"] < left["x"] + left["w"]
                    and left["y"] < right["y"] + right["h"]
                    and right["y"] < left["y"] + left["h"]
                )
                if overlaps:
                    raise ValueError(
                        f"{path}: panels {panel['title']} and {other['title']} overlap"
                    )


def validate_rules() -> None:
    paths = sorted((ROOT / "prometheus-rules").glob("*.json"))
    if len(paths) != 1:
        raise ValueError("exactly one application Prometheus rule source is required")
    groups: list[object] = []
    for path in paths:
        document = json.loads(path.read_text(encoding="utf-8"))
        source_groups = document.get("groups")
        if not isinstance(source_groups, list) or not source_groups:
            raise ValueError(f"{path}: missing Prometheus groups/rules structure")
        groups.extend(source_groups)
        text = path.read_text(encoding="utf-8")
        if any(metric in text for metric in BANNED_PLATFORM_METRICS):
            raise ValueError(f"{path}: contains platform-owned metric sources")
    alerts: dict[str, dict[str, object]] = {}
    for group in groups:
        if not isinstance(group, dict) or not group.get("name") or not group.get("rules"):
            raise ValueError("every Prometheus group requires a name and rules")
        for rule in group["rules"]:
            if "alert" not in rule:
                continue
            alerts[rule["alert"]] = rule
            labels = rule.get("labels", {})
            annotations = rule.get("annotations", {})
            if labels.get("severity") not in {"critical", "warning", "info"}:
                raise ValueError(f"{rule['alert']}: invalid severity")
            required_labels = {
                "team": "sre",
                "environment": "stage",
                "component": "ip-country-api",
                "namespace": "ip-country-api",
                "dashboard_uid": "ip-country-api-overview",
            }
            if any(labels.get(key) != value for key, value in required_labels.items()):
                raise ValueError(f"{rule['alert']}: ownership labels are incomplete")
            if not annotations.get("runbook_url") or not annotations.get("dashboard"):
                raise ValueError(f"{rule['alert']}: runbook and dashboard references are required")
            if "or vector(0)" in rule.get("expr", ""):
                raise ValueError(f"{rule['alert']}: must not hide scrape failure with vector(0)")
    if set(alerts) != set(REQUIRED_ALERTS):
        raise ValueError("application alert catalog does not match the required Stage contract")
    for name, (severity, duration) in REQUIRED_ALERTS.items():
        rule = alerts[name]
        if rule.get("for") != duration or rule.get("labels", {}).get("severity") != severity:
            raise ValueError(f"{name}: severity or duration does not match the contract")
        runbook = str(rule["annotations"]["runbook_url"])
        path_text, anchor = runbook.split("#", 1)
        document = (Path(__file__).resolve().parents[2] / path_text).read_text().lower()
        if f"### {anchor.replace('-', ' ')}" not in document:
            raise ValueError(f"{name}: runbook anchor does not exist")


def main() -> int:
    validate_dashboards()
    validate_rules()
    print("Application monitoring sources are valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
