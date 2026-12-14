#!/usr/bin/env bash
set -Eeuo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
secrets_file="$repo_root/.runtime/stage/secrets.env"
runtime_dir="$repo_root/.runtime/stage"

if [[ ! -f "$secrets_file" || -L "$secrets_file" || ! -O "$secrets_file" ||
      "$(stat -c '%a' "$secrets_file")" != 600 ]]; then
  printf 'Create an owner-only file at %s with mode 0600.\n' "$secrets_file" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
source "$secrets_file"
set +a

test -n "${ARVAN_API_TOKEN:-}"
test -n "${SSH_PRIVATE_KEY_B64:-}"

umask 077
install -d -m 0700 "$runtime_dir" "$runtime_dir/state" "$runtime_dir/plans"
key_tmp=$(mktemp "$runtime_dir/id_rsa.XXXXXX")
trap 'rm -f -- "$key_tmp"' EXIT
printf '%s' "$SSH_PRIVATE_KEY_B64" | base64 --decode >"$key_tmp"
ssh-keygen -y -P '' -f "$key_tmp" >/dev/null
mv -f -- "$key_tmp" "$runtime_dir/id_rsa"
printf 'export TF_VAR_arvan_api_token=%q\n' "$ARVAN_API_TOKEN" >"$runtime_dir/terraform.env"
chmod 0600 "$runtime_dir/terraform.env"

if [[ -n "${KUBECONFIG_B64:-}" ]]; then
  printf '%s' "$KUBECONFIG_B64" | base64 --decode >"$runtime_dir/kubeconfig"
  chmod 0600 "$runtime_dir/kubeconfig"
fi

app_delivery_dir="$runtime_dir/app-delivery"
install -d -m 0700 "$app_delivery_dir"
if [[ -n "${HELM_REGISTRY_READ_USERNAME_B64:-}" ]]; then
  printf '%s' "$HELM_REGISTRY_READ_USERNAME_B64" | base64 --decode >"$app_delivery_dir/helm-reader.username"
  printf '%s' "$HELM_REGISTRY_READ_TOKEN_B64" | base64 --decode >"$app_delivery_dir/helm-reader.token"
  chmod 0600 "$app_delivery_dir/helm-reader.username" "$app_delivery_dir/helm-reader.token"
fi
if [[ -n "${APP_REGISTRY_READ_USERNAME_B64:-}" ]]; then
  printf '%s' "$APP_REGISTRY_READ_USERNAME_B64" | base64 --decode >"$app_delivery_dir/app-reader.username"
  printf '%s' "$APP_REGISTRY_READ_TOKEN_B64" | base64 --decode >"$app_delivery_dir/app-reader.token"
  chmod 0600 "$app_delivery_dir/app-reader.username" "$app_delivery_dir/app-reader.token"
fi
if [[ -n "${APP_DEPLOYER_KUBECONFIG_B64:-}" ]]; then
  printf '%s' "$APP_DEPLOYER_KUBECONFIG_B64" | base64 --decode >"$runtime_dir/app-deployer-kubeconfig"
  chmod 0600 "$runtime_dir/app-deployer-kubeconfig"
fi

export TF_VAR_arvan_api_token="$ARVAN_API_TOKEN"
printf 'Stage runtime materialized under %s with mode 0600.\n' "$runtime_dir"
