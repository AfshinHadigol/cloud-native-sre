#!/usr/bin/env python3
"""Reject stale delivery systems, embedded infrastructure, and credential material."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIPPED_DIRECTORIES = {
    ".cache",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
}
TEXT_SUFFIXES = {"", ".ini", ".json", ".md", ".py", ".sh", ".toml", ".yaml", ".yml"}
IPV4_PATTERN = re.compile(r"(?<![0-9.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9.])")
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "GitLab access token": re.compile(r"glpat-[A-Za-z0-9_-]{20,}"),
    "GitHub access token": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
}


def repository_files() -> list[Path]:
    paths: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in SKIPPED_DIRECTORIES for part in path.parts):
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in {"Dockerfile", ".gitlab-ci.yml"}:
            paths.append(path)
    return paths


def main() -> int:
    if (ROOT / ".github" / "workflows").exists():
        raise ValueError("active GitHub workflow directory is forbidden")
    if list(ROOT.rglob("Chart.yaml")):
        raise ValueError("the app repository must not contain an active Helm Chart")

    banned_history = (
        "previous project",
        "old chart",
        "migration history",
        "github actions",
        "ghcr",
        "runner reassignment",
        "old commit",
        "previous deployment",
        "next phase",
        "future phase",
        "codex instructions",
    )
    for path in repository_files():
        text = path.read_text(encoding="utf-8")
        relative = path.relative_to(ROOT)
        if relative.parts[0] in {"deploy", "docs"} or relative.name in {
            "README.md",
            ".gitlab-ci.yml",
        }:
            match = IPV4_PATTERN.search(text)
            if match:
                raise ValueError(f"{relative}: hard-coded IPv4 address {match.group(0)}")
        lowered = text.lower()
        if path.suffix == ".md":
            for phrase in banned_history:
                if phrase in lowered:
                    raise ValueError(f"{relative}: historical wording {phrase!r}")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                raise ValueError(f"{relative}: possible committed {label}")

    if "APP_CACHE_LOOKUP_IP" in "\n".join(
        path.read_text(encoding="utf-8")
        for path in repository_files()
        if path.resolve() != Path(__file__).resolve()
    ):
        raise ValueError("obsolete APP_CACHE_LOOKUP_IP variable remains")

    print("Repository hard-code, history, workflow, Chart, and credential scans passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as error:
        raise SystemExit(f"repository validation failed: {error}") from None
