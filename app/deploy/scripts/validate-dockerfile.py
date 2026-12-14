#!/usr/bin/env python3
"""Check the source-level container contract without a Docker daemon."""

from pathlib import Path

text = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text(encoding="utf-8")
requirements = (
    "FROM python:3.12.13-slim-bookworm@sha256:",
    'org.opencontainers.image.source="${OCI_SOURCE}"',
    'org.opencontainers.image.revision="${OCI_REVISION}"',
    'org.opencontainers.image.version="${APP_VERSION}"',
    "USER 10001:10001",
    "EXPOSE 8080",
)
missing = [item for item in requirements if item not in text]
if missing:
    raise SystemExit(f"Dockerfile contract missing: {', '.join(missing)}")
for forbidden in ("DATABASE_URL=", "IPINFO_TOKEN="):
    if forbidden in text:
        raise SystemExit(f"Dockerfile contains forbidden value: {forbidden}")
print("Dockerfile source contract is valid")
