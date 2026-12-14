# Terraform Stage Foundation

| File | Responsibility |
| --- | --- |
| `versions.tf` | Terraform compatibility, private local state backend, and exact provider pins. |
| `provider.tf` | ArvanCloud provider authentication from `var.arvan_api_token`. |
| `variables.tf` | Typed input contract and validation. |
| `locals.tf` | Prefix/count node map, rule matrices, discovered IP map, and derived paths. |
| `data.tf` | Required image, SSH-key, Security Group, and post-create server discovery. |
| `main.tf` | One `for_each` server resource for all generated machines. |
| `security.tf` | One Security Group with controller, Kubernetes API, internal K3s, and optional NodePort rules. |
| `inventory.tf` | Ignored `local_file` Ansible inventory generated from real server results. |
| `inventory.tftpl` | Inventory groups, SSH fields, initial server, and future K3s CIDRs. |
| `outputs.tf` | Node identities, IPs, initial server, Security Group, inventory path, and API candidate. |
| `../.runtime/stage/stage.tfvars` | Actual non-secret Stage configuration. |

The local backend writes ignored local state to `.runtime/stage/state/terraform.tfstate`. State, plans, credentials and generated inventory stay below the ignored `.runtime/stage/` directory. Before migrating an existing deployment, back up its state securely and explicitly migrate the backend so Terraform retains its resource identities.

Stage pins the live Ubuntu 24.04 image and the four-vCPU/eight-GiB `g5-8-4-0` flavor by stable ID. Region, zone, 40-GiB disk, and `instance_key_pair_name = "portfolio-bootstrap"` are explicit reviewed inputs, so normal plans do not depend on mutable catalog selection. The existing-key data source and instance precondition require one matching cloud key pair; every new server consumes it through the provider's `key_name` field. The cloud object contains only the Controller public key, and Terraform never transfers private-key material.

`key_name` is create-time bootstrap metadata. Current nodes already authorize the dedicated public key and retain a fallback authorization, so they are not changed solely to align their original metadata. The server lifecycle ignores only `key_name`; new resources still receive the dedicated Stage value, and all other machine and network attributes remain drift-visible.

`controller_cidr` and optional `controller_egress_cidrs` create explicit restricted TCP/22 sources. The variable names and an Internet egress result do not prove NAT or the source seen by a node; only target-side SSH logs or packet capture establish the effective source. The shared Security Group must be present on every active instance port, and no SSH source may be `0.0.0.0/0`. Current Stage evidence and the key-fingerprint contract are recorded once in [the Terraform procedure](../docs/01-terraform.md#ssh-network-and-key-evidence).
