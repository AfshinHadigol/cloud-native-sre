# Ansible and K3s lifecycle

All Ansible commands run from Controller and use only the Terraform-generated Stage Inventory, including its explicit private-identity path. Current nodes retain the matching fallback authorized key for access continuity; that fallback is independent of Terraform's dedicated bootstrap key pair for new instances. K3s is pinned to `v1.36.2+k3s1`; no remote installation script or mutable channel is used.

| Step | Command | Input | Output | Mutation | Failure condition | Verification | Next step |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. Materialize credentials | `scripts/materialize-stage-secrets.sh` | Authorized local credential fields | Mode-0600 `.runtime/stage/id_rsa`, token environment, and kubeconfig when populated | Ignored Controller runtime only | Missing/invalid key or credential | `stat -c %a .runtime/stage/id_rsa` returns `600` | Inspect inventory |
| 2. Inspect inventory | `sed -n '1,120p' .runtime/stage/hosts.ini` | Terraform-generated inventory | Three nodes and one initial-server group | None | Manual/stale targets | Compare with Terraform outputs | Parse graph |
| 3. Parse graph | `make ansible-inventory` | Inventory and repository config | `k3s_servers`, `k3s_initial_server`, and `k3s_cluster` graph | None | Invalid group or duplicate node | Exactly three servers and one initial server | Static checks |
| 4. Static validation | `ansible-playbook -i .runtime/stage/hosts.ini ansible/playbooks/site.yml --syntax-check` | Playbooks, roles, variables, templates | Syntax result | None | YAML/plugin/task error | Syntax, list-hosts, and list-tasks all pass | Preflight |
| 5. Read-only preflight | `make ansible-preflight` | Inventory, SSH key, platform facts, and exclusion inventory | Fresh or installed-consistent assessment | None | Identity, SSH/sudo, OS, capacity, network, runtime, or partial-state failure | Recap is `changed=0 failed=0 unreachable=0` | Prepare |
| 6. Prepare nodes | `make ansible-prepare` | Fresh/consistent nodes and minimal package/module/sysctl contract | Prepared Ubuntu servers | Hostname, packages, swap, modules, sysctls, directories | Any preparation assertion fails | Immediate rerun reaches `changed=0` | Bootstrap |
| 7. Bootstrap initial server | `make k3s-install` (first play) | Inventory-selected initial server, pinned binary/checksum, initial template | One Ready server and embedded-etcd member | Binary/config/unit/service and first datastore | Checksum, API, Ready, or etcd health failure | One Ready etcd node | Join second |
| 8. Join second server | same command (serialized join play) | Initial endpoint and protected in-memory token | Two Ready voters and one leader | Second server membership | Token/API/voter/quorum failure | Two Ready voters, one leader | Join third |
| 9. Join third server | same command (next serial batch) | Same inventory-derived endpoint and policy | Three Ready voters and one leader | Third server membership | API/voter/quorum failure | Three Ready voters, one leader | Export kubeconfig |
| 10. Export kubeconfig | same command (handoff play) | Initial `/etc/rancher/k3s/k3s.yaml` | Mode-0600 Controller kubeconfig and updated `KUBECONFIG_B64` | Authorized credential field and ignored runtime | Invalid YAML, byte mismatch, or Controller API failure | Controller `/readyz` returns `ok` | Verify nodes |
| 11. Verify nodes | `make k3s-verify` | Materialized kubeconfig and inventory map | Three expected Ready server/control-plane/etcd nodes | None | Extra/missing/unready/version/address drift | Exact names, addresses, roles, and version | Verify etcd |
| 12. Verify embedded etcd | same read-only playbook | Node conditions and metrics endpoints | Member names, health, leader, learner count | None | Not three voters, unhealthy member, not one leader, learner present | Three healthy, one leader, zero learners | Verify components |
| 13. Verify system components | same read-only playbook | Kubernetes API | CoreDNS, metrics-server, local-path-provisioner and boundary checks | None | Missing workload, Traefik/ServiceLB, NodePort, forbidden namespace, or external storage | Required workloads Ready and forbidden scope absent | Verify snapshot |
| 14. Verify snapshot | same read-only playbook | K3s snapshot list and config | Schedule/retention plus one deterministic post-bootstrap snapshot | None during verification | Missing/duplicate snapshot or policy drift | Exact snapshot name appears once | Rerun lifecycle |
| 15. Prove idempotency | `ansible-playbook -i .runtime/stage/hosts.ini ansible/playbooks/site.yml` twice | Fully healthy cluster | Two lifecycle recaps | None | Any change, failure, unreachable host, service restart, duplicate snapshot, or kubeconfig rewrite | Final `changed=0 failed=0 unreachable=0` | Terraform no-drift |
| 16. Prove Terraform no-drift | `terraform -chdir=terraform plan -input=false -no-color -detailed-exitcode -var-file=../.runtime/stage/stage.tfvars` | Current local State and live ArvanCloud API | Detailed exit code `0` and `No changes` | Live refresh in memory only; no State write or apply | Any create, change, destroy, replacement, or provider failure | Create/change/destroy/replacement all zero | Review result and commit |

## SSH access contract

Each generated host entry supplies `ansible_host`, `ansible_user`, and an explicit Controller identity that resolves to `.runtime/stage/id_rsa` from the repository root. Ansible-equivalent diagnostics must use those exact values with `BatchMode=yes` and `IdentitiesOnly=yes`; do not use an agent identity, another user, or a different path. This runtime key is a retained fallback authorization for current-node operations, not the `portfolio-bootstrap` bootstrap identity selected for new Terraform instances.

Use bounded tests from Controller. A successful remote command can print `SSH_CONNECTION`; its first field is the source address seen by the node. `ip route get <node-address>` is useful for the selected interface, gateway, and local source, but it cannot prove post-routing translation. An Internet egress address cannot prove the source of the node SSH path.

```bash
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/<node-address>/22'
ssh -vvv -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 \
  -o IdentitiesOnly=yes -i .runtime/stage/id_rsa \
  <ansible-user>@<node-address> 'printf "%s\n" "$SSH_CONNECTION"'
```

Classify the first decisive failure:

- TCP timeout → route, destination address, Security Group attachment/rule, or provider filtering.
- Connection refused → sshd availability or host firewall.
- `Permission denied (publickey)` → determine which identity contract is under test, then inspect its private key, user, and matching target `authorized_keys` entry; TCP and sshd are already reachable.
- Host-key failure → repository `known_hosts`/host-key policy.
- Algorithm negotiation failure → client/server SSH compatibility.

For bootstrap-identity verification, compare the dedicated Controller-private-key-derived public fingerprint with `portfolio-bootstrap` in ArvanCloud and its target `authorized_keys` entry. For Ansible verification, compare `.runtime/stage/id_rsa` only with its separate target authorization. Do not print key contents, edit `authorized_keys`, change sshd, remove the fallback, or weaken the Security Group while an identity or observed source is unresolved.

The deterministic snapshot protects Kubernetes/embedded-etcd state only. It is not a PostgreSQL backup.

Generated verification output belongs under ignored `.runtime/stage/verification/`. Kubeconfig content and the server token must never be copied into verification output.

```mermaid
flowchart LR
  I[Terraform hosts.ini] --> P[Ansible preflight]
  P --> N[Node preparation]
  N --> S1[Initial K3s server]
  S1 --> S2[Second server]
  S2 --> S3[Third server]
  S3 --> E[Embedded etcd quorum]
  E --> K[Kubeconfig]
  K --> V[Verification]
```
