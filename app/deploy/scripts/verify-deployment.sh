#!/usr/bin/env bash
set -Eeuo pipefail

required=(
  HELM_RELEASE KUBE_NAMESPACE APP_NAME APP_REPLICA_COUNT APP_SERVICE_TYPE
  APP_NODE_URLS APP_LOOKUP_TEST_IP IMAGE_REFERENCE SOURCE_COMMIT RELEASE_TAG
  PIPELINE_ID APP_MONITORING_ENABLED APP_METRICS_PATH APP_METRICS_INTERVAL
  APP_PROMETHEUS_RULE_ENABLED APP_DASHBOARD_ENABLED GRAFANA_FOLDER
  RUNTIME_DATABASE_SECRET MIGRATION_DATABASE_SECRET TRUSTED_HOSTS
)
for name in "${required[@]}"; do
  [[ -n "${!name:-}" ]] || {
    printf 'Required deployment verification variable %s is missing.\n' "$name" >&2
    exit 1
  }
done
[[ "$APP_REPLICA_COUNT" =~ ^[1-9][0-9]*$ ]] || {
  echo 'APP_REPLICA_COUNT must be a positive integer.' >&2
  exit 1
}
for name in APP_MONITORING_ENABLED APP_PROMETHEUS_RULE_ENABLED APP_DASHBOARD_ENABLED; do
  [[ "${!name}" == true || "${!name}" == false ]] || {
    printf '%s must be true or false.\n' "$name" >&2
    exit 1
  }
done
bash deploy/scripts/validate-image-reference.sh "$IMAGE_REFERENCE"

helm status "$HELM_RELEASE" --namespace "$KUBE_NAMESPACE" --output json |
  jq -e '.info.status == "deployed"' >/dev/null

selector="app.kubernetes.io/name=$APP_NAME"
deployment_count="$(kubectl -n "$KUBE_NAMESPACE" get deployment -l "$selector" -o json | jq '.items | length')"
[[ "$deployment_count" == 1 ]] || {
  printf 'Expected exactly one Deployment for %s; found %s.\n' "$selector" "$deployment_count" >&2
  exit 1
}
deployment="$(kubectl -n "$KUBE_NAMESPACE" get deployment -l "$selector" -o jsonpath='{.items[0].metadata.name}')"
available="$(kubectl -n "$KUBE_NAMESPACE" get deployment "$deployment" -o jsonpath='{.status.availableReplicas}')"
[[ "${available:-0}" == "$APP_REPLICA_COUNT" ]] || {
  printf 'Available replicas %s do not equal expected %s.\n' "${available:-0}" "$APP_REPLICA_COUNT" >&2
  exit 1
}

deployment_json="$(kubectl -n "$KUBE_NAMESPACE" get deployment "$deployment" -o json)"
jq -e --arg image "$IMAGE_REFERENCE" '.spec.template.spec.containers | any(.image == $image)' <<<"$deployment_json" >/dev/null
jq -e --arg value "$SOURCE_COMMIT" '.metadata.annotations["delivery.platform/source-commit"] == $value' <<<"$deployment_json" >/dev/null
jq -e --arg value "$RELEASE_TAG" '.metadata.annotations["delivery.platform/release-tag"] == $value' <<<"$deployment_json" >/dev/null
jq -e --arg value "$PIPELINE_ID" '.metadata.annotations["delivery.platform/pipeline-id"] == $value' <<<"$deployment_json" >/dev/null
jq -e '.spec.template.spec.automountServiceAccountToken == false' <<<"$deployment_json" >/dev/null
jq -e '.spec.template.spec.securityContext.runAsNonRoot == true' <<<"$deployment_json" >/dev/null
jq -e '.spec.template.spec.containers | all(.securityContext.readOnlyRootFilesystem == true and .securityContext.allowPrivilegeEscalation == false)' <<<"$deployment_json" >/dev/null
jq -e '
  .spec.template.spec.containers[] | select(.name=="application") |
  (.livenessProbe.httpGet.path == "/health/live") and
  (.readinessProbe.httpGet.path == "/health/ready") and
  (.livenessProbe.httpGet.port == "http") and
  (.readinessProbe.httpGet.port == "http") and
  (.livenessProbe.httpGet.httpHeaders == [{"name":"Host","value":"localhost"}]) and
  (.readinessProbe.httpGet.httpHeaders == [{"name":"Host","value":"localhost"}])
' <<<"$deployment_json" >/dev/null
runtime_secret_refs="$(jq -r '.spec.template.spec.containers[] | select(.name=="application") | .envFrom[]?.secretRef.name' <<<"$deployment_json")"
grep -Fxq "$RUNTIME_DATABASE_SECRET" <<<"$runtime_secret_refs"
if grep -Fxq "$MIGRATION_DATABASE_SECRET" <<<"$runtime_secret_refs"; then
  echo 'Deployment must not use the migration database Secret.' >&2
  exit 1
fi
kubectl -n "$KUBE_NAMESPACE" get secret "$APP_NAME-configuration" -o json |
  jq -e '.data.TRUSTED_HOSTS != null' >/dev/null

hook_manifest="$(helm get hooks "$HELM_RELEASE" --namespace "$KUBE_NAMESPACE")"
hook_names="$(sed -n 's/^[[:space:]]*name:[[:space:]]*//p' <<<"$hook_manifest")"
grep -Fxq "$MIGRATION_DATABASE_SECRET" <<<"$hook_names"
if grep -Fxq "$RUNTIME_DATABASE_SECRET" <<<"$hook_names"; then
  echo 'Migration Job must not use the runtime database Secret.' >&2
  exit 1
fi
migration_jobs="$(kubectl -n "$KUBE_NAMESPACE" get jobs -l "$selector,app.kubernetes.io/component=migration" -o json)"
jq -e '[.items[] | select((.status.active // 0) > 0 or (.status.failed // 0) > 0)] | length == 0' <<<"$migration_jobs" >/dev/null

pods_json="$(kubectl -n "$KUBE_NAMESPACE" get pods -l "$selector" -o json)"
pod_count="$(jq '.items | length' <<<"$pods_json")"
[[ "$pod_count" == "$APP_REPLICA_COUNT" ]] || {
  printf 'Pod count %s does not equal expected %s.\n' "$pod_count" "$APP_REPLICA_COUNT" >&2
  exit 1
}
ready_count="$(jq '[.items[] | select(.status.phase == "Running" and (.status.containerStatuses | length > 0) and all(.status.containerStatuses[]; .ready))] | length' <<<"$pods_json")"
[[ "$ready_count" == "$APP_REPLICA_COUNT" ]] || {
  printf 'Ready Pod count %s does not equal expected %s.\n' "$ready_count" "$APP_REPLICA_COUNT" >&2
  exit 1
}
if (( APP_REPLICA_COUNT > 1 )); then
  affinity_count="$(jq '[.items[] | select(.spec.affinity.podAntiAffinity != null)] | length' <<<"$pods_json")"
  unique_nodes="$(jq '[.items[].spec.nodeName] | unique | length' <<<"$pods_json")"
  [[ "$affinity_count" == "$APP_REPLICA_COUNT" && "$unique_nodes" == "$APP_REPLICA_COUNT" ]] || {
    echo 'Replicated Pods do not satisfy the required anti-affinity contract.' >&2
    exit 1
  }
fi
jq -e '[.items[] | .spec.volumes[]? | select((.secret.secretName? // "") | test("default-token|kube-api-access"))] | length == 0' <<<"$pods_json" >/dev/null

service_count="$(kubectl -n "$KUBE_NAMESPACE" get service -l "$selector" -o json | jq '.items | length')"
[[ "$service_count" == 1 ]] || {
  printf 'Expected exactly one Service for %s; found %s.\n' "$selector" "$service_count" >&2
  exit 1
}
service_json="$(kubectl -n "$KUBE_NAMESPACE" get service -l "$selector" -o json)"
jq -e --arg value "$APP_SERVICE_TYPE" '.items[0].spec.type == $value' <<<"$service_json" >/dev/null
if [[ "$APP_SERVICE_TYPE" == NodePort ]]; then
  [[ -n "${APP_NODE_PORT:-}" ]] || {
    echo 'APP_NODE_PORT is required for NodePort verification.' >&2
    exit 1
  }
  jq -e --argjson value "$APP_NODE_PORT" '.items[0].spec.ports[0].nodePort == $value' <<<"$service_json" >/dev/null
fi
if [[ "$(kubectl auth can-i list ingresses.networking.k8s.io --namespace "$KUBE_NAMESPACE")" == yes ]]; then
  [[ "$(kubectl -n "$KUBE_NAMESPACE" get ingress -o json | jq '.items | length')" == 0 ]] || {
    echo 'Unexpected Ingress exists in the application namespace.' >&2
    exit 1
  }
else
  echo 'Ingress absence check skipped: the namespace deployer intentionally cannot list Ingresses.'
fi
[[ "$(kubectl -n "$KUBE_NAMESPACE" get service -o json | jq '[.items[] | select(.spec.type=="LoadBalancer")] | length')" == 0 ]] || {
  echo 'Unexpected LoadBalancer Service exists in the application namespace.' >&2
  exit 1
}

if [[ "$APP_MONITORING_ENABLED" == true ]]; then
  service_monitors="$(kubectl -n "$KUBE_NAMESPACE" get servicemonitors.monitoring.coreos.com -l "$selector" -o json)"
  jq -e --arg path "$APP_METRICS_PATH" --arg interval "$APP_METRICS_INTERVAL" \
    '(.items | length) == 1 and (.items[0].spec.endpoints | any(.port == "http" and .path == $path and .interval == $interval))' \
    <<<"$service_monitors" >/dev/null
fi

if [[ "$APP_PROMETHEUS_RULE_ENABLED" == true ]]; then
  prometheus_rules="$(kubectl -n "$KUBE_NAMESPACE" get prometheusrules.monitoring.coreos.com -l "$selector" -o json)"
  jq -e '(.items | length) == 1 and (.items[0].spec.groups | length) > 0' <<<"$prometheus_rules" >/dev/null
fi

if [[ "$APP_DASHBOARD_ENABLED" == true ]]; then
  dashboards="$(kubectl -n "$KUBE_NAMESPACE" get configmaps -l "$selector,grafana_dashboard=1" -o json)"
  jq -e --arg folder "$GRAFANA_FOLDER" \
    '(.items | length) == 1 and .items[0].metadata.annotations["grafana_folder"] == $folder and (.items[0].data | length) > 0' \
    <<<"$dashboards" >/dev/null
fi

IFS=',' read -r -a node_urls <<<"$APP_NODE_URLS"
(( ${#node_urls[@]} > 0 )) || {
  echo 'APP_NODE_URLS contains no endpoints.' >&2
  exit 1
}
for raw_url in "${node_urls[@]}"; do
  url="${raw_url#"${raw_url%%[![:space:]]*}"}"
  url="${url%"${url##*[![:space:]]}"}"
  url="${url%/}"
  [[ "$url" =~ ^https?://[^[:space:],]+$ ]] || {
    printf 'Invalid APP_NODE_URLS entry: %s\n' "$url" >&2
    exit 1
  }
  curl --fail --silent --show-error --max-time 15 "$url/health/live" >/dev/null
  curl --fail --silent --show-error --max-time 15 "$url/health/ready" >/dev/null
  untrusted_status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
    --max-time 15 -H 'Host: untrusted.example.test' "$url/health/live")"
  expected_untrusted_status=400
  [[ "$TRUSTED_HOSTS" == "*" ]] && expected_untrusted_status=200
  [[ "$untrusted_status" == "$expected_untrusted_status" ]] || {
    printf 'Arbitrary Host returned HTTP %s instead of %s at %s.\n' \
      "$untrusted_status" "$expected_untrusted_status" "$url" >&2
    exit 1
  }
  payload="$(jq -cn --arg ip "$APP_LOOKUP_TEST_IP" '{ip: $ip}')"
  curl --fail --silent --show-error --max-time 15 \
    -H 'Content-Type: application/json' --data "$payload" "$url/api/v1/lookups" >/dev/null
  curl --fail --silent --show-error --max-time 15 \
    -H 'Content-Type: application/json' --data "$payload" "$url/api/v1/lookups" |
    jq -e '.source == "database"' >/dev/null
done

printf 'Verified release %s in namespace %s at immutable image %s.\n' \
  "$HELM_RELEASE" "$KUBE_NAMESPACE" "$IMAGE_REFERENCE"
