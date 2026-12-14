#!/usr/bin/env bash
set -euo pipefail

helm_bin=${HELM_BIN:?HELM_BIN is required}
chart=${1:?chart directory is required}
output=${2:?output directory is required}
tests="$chart/tests"
mkdir -p "$output"

"$helm_bin" lint "$chart" -f "$tests/values-clusterip.yaml"
"$helm_bin" template contract "$chart" -f "$tests/values-clusterip.yaml" >"$output/clusterip.yaml"
"$helm_bin" template contract "$chart" -f "$tests/values-nodeport.yaml" >"$output/nodeport.yaml"
"$helm_bin" template contract "$chart" -f "$tests/values-existing-secrets.yaml" >"$output/existing-secrets.yaml"
"$helm_bin" template contract "$chart" -f "$tests/values-monitoring-disabled.yaml" >"$output/monitoring-disabled.yaml"
"$helm_bin" template contract "$chart" -f "$tests/values-monitoring.yaml" \
  --api-versions monitoring.coreos.com/v1/ServiceMonitor \
  --api-versions monitoring.coreos.com/v1/PrometheusRule >"$output/monitoring.yaml"
"$helm_bin" template handoff "$chart" \
  -f "$tests/values-nodeport.yaml" \
  -f "$tests/values-existing-secrets.yaml" \
  -f "$tests/values-monitoring.yaml" \
  --api-versions monitoring.coreos.com/v1/ServiceMonitor \
  --api-versions monitoring.coreos.com/v1/PrometheusRule >"$output/complete-handoff.yaml"
"$helm_bin" template runtime-migration "$chart" \
  -f "$tests/values-clusterip.yaml" \
  -f "$tests/values-existing-secrets.yaml" >"$output/runtime-migration.yaml"

if "$helm_bin" template invalid "$chart" -f "$tests/values-invalid.yaml" >"$output/invalid-digest.txt" 2>&1; then exit 1; fi
if "$helm_bin" template invalid "$chart" -f "$tests/values-nodeport.yaml" --set service.nodePort=29999 >"$output/invalid-nodeport.txt" 2>&1; then exit 1; fi
if "$helm_bin" template invalid "$chart" -f "$tests/values-clusterip.yaml" --set application.name= >"$output/missing-name.txt" 2>&1; then exit 1; fi
if "$helm_bin" template invalid "$chart" -f "$tests/values-monitoring.yaml" >"$output/missing-monitoring-crd.txt" 2>&1; then exit 1; fi
if "$helm_bin" template invalid "$chart" -f "$tests/values-invalid-probe-header.yaml" >"$output/invalid-probe-header.txt" 2>&1; then exit 1; fi

python3 "$tests/validate-render.py" \
  "$output/clusterip.yaml" "$output/nodeport.yaml" "$output/existing-secrets.yaml" \
  "$output/monitoring-disabled.yaml" "$output/monitoring.yaml" "$output/complete-handoff.yaml" \
  "$output/runtime-migration.yaml"

test "$(grep -Rho 'image: [^ ]*' "$output"/*.yaml | sed 's/^image: //' | grep -vc '@sha256:' || true)" -eq 0
test "$(grep -Rho '^kind: ' "$output/complete-handoff.yaml" | wc -l)" -eq 7
! grep -RIE 'DATABASE_URL|password:|token:' "$output"/*.yaml
! grep -RIE '(37\.32|95\.38|185\.231)\.[0-9]+\.[0-9]+' "$chart"
! grep -RIE 'value:[[:space:]]*["'\'']?\*["'\'']?[[:space:]]*$' "$chart"
printf 'helm_test=passed\n'
