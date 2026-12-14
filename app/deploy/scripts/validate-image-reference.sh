#!/usr/bin/env bash
set -Eeuo pipefail

reference="${1:-}"
[[ "$reference" =~ ^[^[:space:]@]+@sha256:[0-9a-f]{64}$ ]] || {
  echo 'Expected an immutable OCI image reference (<repository>@sha256:<64 hex>).' >&2
  exit 1
}
