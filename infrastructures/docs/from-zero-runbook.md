# From-zero Stage runbook

This runbook builds and verifies the dedicated `stage` environment. Run administrative commands on Controller. Stop immediately when a stated invariant fails; do not continue with a partial platform.

## Lifecycle

```mermaid
flowchart TD
  C[Provision Controller] --> T[Install pinned tools]
  T --> G[Clone the portfolio source]
  G --> S[Configure Stage inputs]
  S --> B[Verify bootstrap key and materialize credentials]
  B --> P[Terraform init, validate, plan and review]
  P -->|explicit yes| A[Apply reviewed Stage plan]
  A --> I[Verify generated inventory]
  I --> H[Verify dedicated and Inventory SSH access]
  H --> K[Converge K3s and embedded etcd]
  K --> M[Converge monitoring]
  M --> D[Converge CloudNativePG and database catalog]
  D --> Delivery[Provision application delivery handoff]
  Delivery --> V[Configure protected GitLab variables]
  V --> R[Push one protected timestamped release tag]
  R --> O[Verify application and observability]
  O --> X[Two zero-change Ansible runs]
  X --> N[Terraform live-refresh no-drift plan]
```

## 1. Provision Controller

- Purpose: provide the fixed administrative host outside Terraform scope.
- Command: provision an Ubuntu 24.04 amd64 host at the operator-supplied `controller_management_address`, then log in as the authorized operator.
- Input: external provider account and Controller SSH access.
- Expected output: a reachable Controller with `$HOME/cloud-native-sre` available.
- Mutation: creates only the externally managed Controller.
- Stop condition: wrong OS/architecture, untrusted access, or insufficient disk/network capacity.
- Verification: `uname -m && . /etc/os-release && printf '%s\n' "$PRETTY_NAME"` reports `x86_64` and Ubuntu 24.04.

## 2. Install Controller tools

- Purpose: provide the exact lifecycle clients.
- Command: install Git, Make, OpenSSH client, curl, jq, Python 3, Ansible, Terraform `1.15.8`, and kubectl `v1.36.2`; verify downloaded binaries against their published checksums. Helm is materialized by `make helm-tool` when required.
- Input: outbound package, Terraform, Kubernetes binary, Helm distribution, and Ansible collection access.
- Expected output: every client starts and reports the selected version.
- Mutation: Controller packages and binaries only.
- Stop condition: checksum, signature, version, or executable-path mismatch.
- Verification: `git --version; make --version; ansible --version; terraform version; kubectl version --client`.

## 3. Clone the source

Clone your authorized copy of the monorepo to `$HOME/cloud-native-sre`. Work from its `infrastructures/` directory for platform operations. For GitLab delivery, point an authorized GitLab application project at the contents of `app/` so its existing root CI configuration and relative paths apply.

## 4. Verify the Terraform bootstrap key pair

- Purpose: prove that every newly created instance will receive the dedicated Controller public identity.
- Command: verify in the ArvanCloud account the key pair configured by `instance_key_pair_name`, inspect only its public fingerprint, and derive the Controller public fingerprints without printing private-key content:

  ```bash
  test ! -L "$BOOTSTRAP_KEY_PATH"
  test "$(stat -c %a "$(dirname "$BOOTSTRAP_KEY_PATH")")" = 700
  test "$(stat -c %a "$BOOTSTRAP_KEY_PATH")" = 600
  ssh-keygen -y -f "$BOOTSTRAP_KEY_PATH" | ssh-keygen -lf -
  ssh-keygen -y -f "$BOOTSTRAP_KEY_PATH" | ssh-keygen -E md5 -lf -
  ```

- Input: read-only ArvanCloud access, the existing dedicated Controller private identity, and your selected bootstrap key pair.
- Expected output: one cloud key pair whose public fingerprint matches the Controller-derived fingerprint and this Stage input:

```hcl
instance_key_pair_name = "portfolio-bootstrap"
```

- Mutation: none; Terraform never reads, owns, or transfers this private identity.
- Stop condition: missing or ambiguous cloud key, fingerprint mismatch, unsafe private-key permissions, or another active Stage key-pair value.
- Verification: require identical SHA256 and MD5 public fingerprints and confirm `terraform/main.tf` assigns `key_name = var.instance_key_pair_name`.

## 5. Configure Stage credentials and Terraform inputs

- Purpose: populate the authorized private Stage credential source without printing values.
- Copy the mode-restricted examples using the [infrastructure setup](../README.md#credentials). Fill both local files using the bootstrap key pair verified above.
- Input: `ARVAN_API_TOKEN`, `SSH_PRIVATE_KEY_B64`, and any established `KUBECONFIG_B64`, `APP_DEPLOYER_KUBECONFIG_B64`, and Registry reader fields.
- Expected output: a readable credential source with no duplicate keys.
- Mutation: the local mode-0600 credential file.
- Stop condition: missing field, malformed Base64, or unauthorized credential.
- Verification: `git check-ignore .runtime/stage/secrets.env` without displaying the file.

## 6. Materialize credentials

- Purpose: create mode-restricted runtime files for tools.
- Command: `make secrets`.
- Input: the Stage credential source.
- Expected output: `.runtime/stage/terraform.env`, `.runtime/stage/id_rsa`, and available kubeconfigs/Registry files.
- Mutation: ignored `.runtime/stage/` only.
- Stop condition: invalid token, Base64, SSH private key, or file mode.
- Verification: `test "$(stat -c %a .runtime/stage)" = 700 && test "$(stat -c %a .runtime/stage/id_rsa)" = 600 && ssh-keygen -y -f .runtime/stage/id_rsa >/dev/null`.

The materialized `.runtime/stage/id_rsa` is the Ansible identity declared by the generated inventory. Authorize its public key during bootstrap when using a separate key. That fallback is not the Terraform bootstrap identity for new instances. No key is removed or rotated by this lifecycle.

## 7. Initialize Terraform

- Purpose: initialize the private local backend and pinned providers.
- Command: `make terraform-init`.
- Input: Terraform source, State path, lock file, and materialized token.
- Expected output: successful backend and provider initialization.
- Mutation: `.terraform/` provider cache only.
- Stop condition: backend, provider checksum, or version failure.
- Verification: command exit code zero and Terraform `1.15.8` in its output.

## 8. Validate Terraform

- Purpose: prove formatting, schema, and variable contracts.
- Command: `make terraform-validate`.
- Input: `terraform/` and `.runtime/stage/stage.tfvars`.
- Expected output: formatting check and `Success! The configuration is valid.`
- Mutation: none.
- Stop condition: any formatting or validation error.
- Verification: command exit code zero.

## 9. Create the Stage plan

- Purpose: refresh live ArvanCloud state and save the exact proposed actions.
- Command: `make terraform-plan`.
- Input: Stage tfvars, token, local State, and live API.
- Expected output: `.runtime/stage/plans/stage.tfplan` and its readable rendering.
- Mutation: saved plan files only; live refresh remains in memory and does not mutate cloud resources or State.
- Stop condition: provider failure or actions outside the three generated servers and shared Security Group contract.
- Verification: `terraform -chdir=terraform show -no-color ../.runtime/stage/plans/stage.tfplan`, then verify the bootstrap key selected for every planned server creation:

  ```bash
  terraform -chdir=terraform show -json ../.runtime/stage/plans/stage.tfplan |
    jq -r '.resource_changes[] | select(.type == "arvancloud_iaas_server" and (.change.actions | index("create"))) | [.address, .change.after.key_name] | @tsv'
  ```

  Every emitted key name must match the configured bootstrap key pair.

## 10. Review creates, updates, deletes, and replacements

- Purpose: approve exact cloud scope before any apply.
- Command: `terraform -chdir=terraform show -json ../.runtime/stage/plans/stage.tfplan | jq '[.resource_changes[] | {address,actions:.change.actions}]'`.
- Input: the just-created binary plan.
- Expected output: only intended Stage actions; a new environment has three machine creates plus declared Security Group resources.
- Mutation: none.
- Stop condition: any unexplained update, delete, replacement, Controller/GitLab target, unexpected name, or count other than three.
- Verification: manually reconcile the JSON action list with `.runtime/stage/stage.tfvars`.

## 11. Apply through the Make safety gate

- Purpose: regenerate, confirm, and apply the exact reviewed Stage plan.
- Command: `make terraform-all`; type `yes` only after the regenerated plan matches step 10.
- Input: valid Terraform configuration, credentials, and explicit operator confirmation.
- Expected output: applied infrastructure, generated inventory, runtime output JSON, and immediate no-drift plan.
- Mutation: may create or change ArvanCloud resources and local Terraform State.
- Stop condition: regenerated-plan difference, prompt mismatch, partial apply, or non-zero no-drift exit.
- Verification: `make terraform-output` writes `.runtime/stage/verification/terraform-outputs.json`.

## 12. Verify generated inventory

- Purpose: prove Ansible targets come from real Terraform outputs.
- Command: `make ansible-inventory`.
- Input: `.runtime/stage/hosts.ini` and materialized SSH key.
- Expected output: exactly `stage-k3s-01..03`, one initial server, and the K3s cluster group.
- Mutation: none.
- Stop condition: Controller present as a target, duplicate/missing node, stale address, or invalid key path.
- Verification: compare the inventory addresses with `.runtime/stage/verification/terraform-outputs.json` without displaying credentials.

## 13. Verify SSH access

Before connecting, verify host fingerprints through a trusted channel and enroll them in the controller known_hosts file.

- Purpose: prove TCP/22, the dedicated bootstrap identity, and the generated Inventory identity before changing any node.
- Command: for every generated address, run the bounded route, TCP, and dedicated Controller identity checks:

```bash
ip route get <node-address>
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/<node-address>/22'
ssh -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 \
  -o IdentitiesOnly=yes -i "$BOOTSTRAP_KEY_PATH" \
  <ansible-user>@<node-address> 'printf "%s\n" "$SSH_CONNECTION"'
```

- Input: `.runtime/stage/hosts.ini`, restricted TCP/22 policy, `$BOOTSTRAP_KEY_PATH` for the dedicated bootstrap check, and the Inventory-declared `.runtime/stage/id_rsa` identity for Ansible.
- Expected output: successful dedicated-key SSH and successful `make ansible-preflight` on all three Inventory nodes.
- Mutation: none; no key, `authorized_keys`, sshd setting, or Security Group is changed.
- Stop condition: route/TCP failure, host-key or algorithm failure, `Permission denied`, fingerprint mismatch, unexpected source address, or Ansible preflight failure.
- Verification: confirm that the target entry has the dedicated fingerprint without printing key content, then run the Inventory identity check:

```bash
ssh -o IdentitiesOnly=yes -i "$BOOTSTRAP_KEY_PATH" \
  <ansible-user>@<node-address> \
  'sudo grep -F portfolio-bootstrap /home/<ansible-user>/.ssh/authorized_keys' |
  ssh-keygen -lf -
make ansible-preflight
```

The route command reports Controller's selected local source; it is not target-side proof. The first field of `SSH_CONNECTION`, the target sshd journal, or a bounded target-side packet capture establishes the effective source seen by the node. Require the dedicated Controller, cloud, and target fingerprints to correspond. The generated Inventory uses `.runtime/stage/id_rsa`, whose fallback authorization remains separate from the Terraform bootstrap chain. Stop instead of adding `0.0.0.0/0`, editing `authorized_keys`, recreating an instance, or assuming NAT. See the [full SSH decision tree](02-ansible-k3s.md#ssh-access-contract).

## 14. Run the K3s lifecycle

- Purpose: prepare the three machines, install pinned K3s, form embedded-etcd quorum, and verify it.
- Command: `make k3s`.
- Input: inventory, SSH key, pinned K3s checksum/version, and CIDRs.
- Expected output: three Ready server/control-plane/etcd nodes, three voters, one leader, and administrative kubeconfig.
- Mutation: operating-system prerequisites, K3s services, datastore, and ignored kubeconfig.
- Stop condition: unreachable host, checksum mismatch, partial join, unhealthy quorum, or verification failure.
- Verification: `make k3s-verify` reports zero failures and unreachable hosts.

## 15. Run the monitoring lifecycle

- Purpose: install and verify kube-prometheus-stack, dashboards, alerts, and discovery.
- Command: `make monitoring`.
- Input: healthy K3s, pinned Chart, dashboard JSON, alert sources, and Grafana credential field.
- Expected output: Ready monitoring workloads, private Prometheus/Alertmanager, Grafana NodePort, UP targets, and source-controlled dashboard catalog.
- Mutation: monitoring Namespace resources and Grafana credential only when absent.
- Stop condition: DOWN target, invalid query/rule, duplicate UID, wrong folder, failed routing, or storage failure.
- Verification: `make monitoring-verify`.

## 16. Run the PostgreSQL lifecycle

- Purpose: install CloudNativePG and reconcile the three-instance database cluster.
- Command: `make postgresql`.
- Input: healthy K3s/monitoring and pinned operator/PostgreSQL images.
- Expected output: one primary, two replicas on separate nodes, synchronous standby, internal Services, and UP metrics targets.
- Mutation: `cnpg-system` and `database` resources and three local-path PVCs.
- Stop condition: no primary, fewer than two replicas, shared-node placement, public Service, unbound PVC, or alert/query failure.
- Verification: `make postgresql-verify`.

## 17. Provision database and roles

- Purpose: reconcile the reviewed `ip_country` catalog and least-privilege identities.
- Command: `make postgresql-databases`.
- Input: `platform/postgresql/databases/stage.yml` and healthy cluster.
- Expected output: database, owner/migration/runtime roles, stable Secrets, extension, schema, and grants.
- Mutation: catalog-named Kubernetes and PostgreSQL resources.
- Stop condition: invalid identifier, duplicate Secret, login failure, missing extension, or excessive runtime privilege.
- Verification: rerun `make postgresql-databases` and require `changed=0`.

## 18. Provision application delivery RBAC

- Purpose: create the bounded application deployment handoff.
- Command: `make app-delivery-provision`.
- Input: healthy cluster, GitLab/Registry reachability, and Registry reader credentials.
- Expected output: application Namespace, deployer ServiceAccount/Role/RoleBinding, pull Secret, and restricted kubeconfig.
- Mutation: delivery resources in `ip-country-api` and Registry CA trust on nodes when needed.
- Stop condition: excessive RBAC, invalid TLS, Registry scope failure, or node regression.
- Verification: `make app-delivery-verify`.

## 19. Publish application database Secrets

- Purpose: copy only approved runtime and migration credentials into the application Namespace.
- Command: `make app-database-secrets-publish`.
- Input: source database Secrets and existing `ip-country-api` Namespace.
- Expected output: `ip-country-database` and `ip-country-database-migration` with distinct identities.
- Mutation: exactly two application-Namespace Secrets.
- Stop condition: missing source/target, identical roles, key mismatch, or value exposure.
- Verification: inspect Secret names/types/keys only; never decode values into logs.

## 20. Configure GitLab variables

- Purpose: provide protected, environment-scoped application deployment inputs.
- Command: configure the variables listed in the app repository’s `docs/ci-cd-variables.md` for scope `production`, including the restricted File variable `KUBE_CONFIG`.
- Input: application handoff metadata, exact Chart reference/version, URLs, monitoring switches, and provider credential.
- Expected output: all required variables protected and correctly scoped.
- Mutation: GitLab project variable metadata only.
- Stop condition: administrative kubeconfig, unprotected secret, mutable Chart version, missing node URL, or wildcard trusted hosts outside Stage.
- Verification: use GitLab’s variable list to verify names/type/scope without revealing values.

The deploy Runner requires outbound access to Alpine package repositories, the Helm distribution endpoint, and the Kubernetes binary endpoint.

## 21. Create a protected production tag

- Purpose: trigger one immutable application release from current remote `main`.
- Command:

  ```bash
  cd "$GITLAB_APP_CHECKOUT"
  git fetch origin main --tags
  test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
  release_tag="prod-$(date +%-m.%-d.%Y-%H%M)"
  test -z "$(git tag --list "$release_tag")"
  git tag "$release_tag" "$(git rev-parse origin/main)"
  git push origin "refs/tags/$release_tag"
  ```

- Input: clean app `main`, protected `prod-*` rule, and Controller time.
- Expected output: exactly one new tag pointing to remote main.
- Mutation: one Git tag and one release pipeline.
- Stop condition: dirty/divergent branch, existing tag name, unprotected pattern, or tag target mismatch.
- Verification: `test "$(git rev-list -n1 "$release_tag")" = "$(git rev-parse origin/main)"`.

## 22. Verify application release

- Purpose: require successful validate, image, deploy, migration, and rollout jobs.
- Command: inspect the tag pipeline in GitLab and require `build_validate`, `build_image`, and `deploy` success; then run the app’s `deploy/scripts/verify-deployment.sh` with the protected deployment environment.
- Input: successful protected tag pipeline and restricted kubeconfig.
- Expected output: immutable digest deployment and three Ready replicas.
- Mutation: Helm release resources in `ip-country-api`.
- Stop condition: failed job, mutable image, failed migration, or fewer than three Ready replicas.
- Verification: `kubectl --kubeconfig .runtime/stage/kubeconfig -n ip-country-api get deployment,pod`.

## 23. Verify Prometheus, Grafana, and Alertmanager

- Purpose: prove declarative target discovery, Git-owned dashboard provisioning, alert evaluation, routing, inhibition, cleanup, and healthy steady state.
- Command:

  ```bash
  make monitoring-verify
  make postgresql-verify
  ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook \
    -i .runtime/stage/hosts.ini ansible/playbooks/12-verify-monitoring.yml \
    -e monitoring_run_smoke_test=true
  ```

- Input: healthy application/platform workloads, administrative kubeconfig, Grafana Secret, dashboard ConfigMaps, Prometheus rules, and Alertmanager routing configuration.
- Expected output: every expected target UP, 19 unique dashboards in the expected folders, smoke alerts delivered to their severity receivers, correlated warnings inhibited, temporary resources removed, and Watchdog as the only final firing alert.
- Mutation: one bounded temporary PrometheusRule created and deleted by the smoke test; verification commands are otherwise read-only.
- Stop condition: any unexplained DOWN target, query error, missing/duplicate/misfiled dashboard, route or inhibition mismatch, cleanup failure, or unexpected final alert.
- Verification: rerun `make monitoring-verify` and require a read-only passing recap without printing the Grafana password.

## 24. Prove Ansible idempotency

- Purpose: prove declarative convergence has stabilized.
- Command, twice:

  ```bash
  ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook \
    -i .runtime/stage/hosts.ini ansible/playbooks/site.yml
  ```

- Input: fully healthy platform.
- Expected output: each recap reports `changed=0 failed=0 unreachable=0`.
- Mutation: none in converged state.
- Stop condition: any change, failure, unreachable host, restart, Secret rewrite, or duplicate resource.
- Verification: compare both recaps; both must be zero.

## 25. Prove Terraform no drift

- Purpose: close acceptance with a full live cloud refresh.
- Command: `source .runtime/stage/terraform.env && terraform -chdir=terraform plan -input=false -no-color -detailed-exitcode -var-file=../.runtime/stage/stage.tfvars -out=../.runtime/stage/final-no-drift.tfplan`.
- Input: current State, Stage tfvars, token, and live ArvanCloud API.
- Expected output: `No changes` and detailed exit code `0`.
- Mutation: ignored plan only; live refresh remains in memory, with no State write, and this acceptance plan is never applied.
- Stop condition: create, update, delete, replacement, or provider error.
- Verification: `terraform -chdir=terraform show -json ../.runtime/stage/final-no-drift.tfplan | jq '[.resource_changes[] | select(.change.actions != ["no-op"])] | length'` returns `0`.
