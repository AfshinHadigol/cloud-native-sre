# Terraform Stage flow

## Resource model

The private local backend owns `.runtime/stage/state/terraform.tfstate`. One `for_each` server resource derives stable zero-padded names from `instance_name_prefix` and `instance_count`; Stage produces `stage-k3s-01` through `stage-k3s-03`. Terraform correlates managed server IDs with live public addresses, creates one shared Security Group with typed rules, and renders the Ansible inventory from real outputs. No token is an output.

## SSH, network, and key evidence

Stage declares restricted SSH ingress through `controller_cidr` and optional `controller_egress_cidrs`. Those input names describe configured source CIDRs; they do not prove address translation. The shared Security Group is attached to each instance's active network port, and no TCP/22 rule uses `0.0.0.0/0`.

Derive the controller SSH allowlist from the source address observed by the nodes. Use `ip route get <node-address>` for local routing and target-side SSH logs to confirm the address after any NAT. Set `controller_cidr` and `controller_egress_cidrs` to the required restricted networks.

`instance_key_pair_name` is the single bootstrap-key input. Choose a key pair that exists in your ArvanCloud account; `arvancloud_iaas_server.nodes[*].key_name` consumes it, and the existing-key data source plus resource precondition require exactly one matching ArvanCloud key pair. The cloud object contains the Controller public key only. Cloud-init authorizes that public key for the image user during creation, while the matching private identity remains on Controller and is never stored or transferred by Terraform.

The provider treats a changed `key_name` on an existing server as an update that makes its public addresses unknown during planning, cascading into destructive Security Group rule churn. Healthy K3s/etcd members therefore retain their existing bootstrap metadata. The instance lifecycle ignores only `key_name`; it does not ignore names, images, flavors, disks, networking, HA, or Security Groups. New resources still evaluate `key_name = var.instance_key_pair_name` and use the configured key from first boot. Verify the configured public key after bootstrap and authorize a distinct Ansible key if needed.

The generated Ansible Inventory explicitly declares `.runtime/stage/id_rsa` as its Controller-side private identity, and `scripts/materialize-stage-secrets.sh` materializes that file. Current nodes retain the matching public key as a fallback authorization; it is not the Terraform bootstrap-key source. Verify the dedicated chain by comparing the Controller-private-key-derived public fingerprint, the ArvanCloud public fingerprint, and the dedicated entry in target `authorized_keys`; verify the Ansible fallback chain separately.

## Execution steps

| Step | Command | Input | Output | Mutation | Failure condition | Next step |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Copy the shipped examples into `.runtime/stage/` and fill them | Operator inputs | Stage vars and credentials | Local mode-0600 configuration | Missing required settings | Materialize the key |
| 2 | `make secrets` | Local credential values | `.runtime/stage/terraform.env` and `.runtime/stage/id_rsa` | Writes ignored mode-0600 runtime material | Invalid token, base64, or private key | Initialize |
| 3 | `make terraform-init` | Terraform 1.15.8 on `PATH`, version constraints, and backend | `.terraform/` and lock verification | Downloads pinned providers and initializes local backend | Version, registry, or backend failure | Validate |
| 4 | `make terraform-validate` | Terraform source and Stage tfvars contract | Formatting and validation result | No cloud mutation | Formatting, schema, or validation error | Plan |
| 5 | `make terraform-plan` | Runtime token, Stage tfvars, and current state | Local binary and readable plans | Writes plan artifacts; live refresh is in memory with no cloud or State mutation | Provider error or unexpected action | Review |
| 6 | `terraform -chdir=terraform show -no-color ../.runtime/stage/plans/stage.tfplan` | Exact saved plan | Human-readable scope | None | Count/type/name/scope differs from intent | Apply exact plan |
| 7 | `make terraform-apply` | Reviewed saved plan | Arvan resources, local state, and inventory | Applies only the saved plan | Apply error or partial state | Repair and re-plan, or export outputs |
| 8 | `make terraform-output` | Applied state | `.runtime/stage/verification/terraform-outputs.json` | Writes ignored runtime verification output only | Missing or invalid JSON output | Inspect inventory |
| 9 | `ansible-inventory --inventory .runtime/stage/hosts.ini --graph` | Terraform-generated inventory | Parsed group graph | None | Wrong count, duplicate/old IP, or invalid group | Final refresh |
| 10 | `terraform -chdir=terraform plan -no-color -input=false -detailed-exitcode -var-file=../.runtime/stage/stage.tfvars` | Applied state and live API | Exit 0 and `No changes` | Read-only full refresh | Exit 2 or provider error | Hand off to Ansible lifecycle |

Always regenerate and review a saved plan after a partial apply or input correction; never reuse a stale plan. Apply only the exact reviewed binary. The final command must use normal live refresh—never `-refresh=false`.

## Data flow

```mermaid
flowchart LR
  S[secrets.env] --> T[Terraform]
  V[stage.tfvars] --> T
  T --> A[ArvanCloud]
  A --> G[Security Group]
  A --> N[N generated machines]
  N --> O[Real public IP outputs]
  O --> I[hosts.ini]
  I --> P[Ansible lifecycle]
```

The generated inventory contains the current public addresses, configured SSH user, materialized runtime key path, initial-server group, and K3s pod/service CIDRs. Terraform execution does not run an Ansible playbook.
