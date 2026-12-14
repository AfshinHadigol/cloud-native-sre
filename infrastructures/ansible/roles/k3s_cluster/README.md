# k3s_cluster

Purpose: install the checksum-pinned K3s binary, bootstrap the inventory-selected initial server, join the other servers serially, create one deterministic etcd snapshot, and export the administrative kubeconfig.

- Targets: `k3s_initial_server`, then `k3s_servers:!k3s_initial_server` with `serial: 1`
- Required variables: pinned version/checksum, inventory-derived initial address, CIDRs, Flannel/disable/encryption/snapshot policy, and runtime credential paths
- Mutations: binary, configuration, systemd unit/service, embedded-etcd membership, one snapshot, Controller kubeconfig, and only `KUBECONFIG_B64` in the Challenge file
- Idempotency: unchanged binary/config/unit are not rewritten or restarted; joined members, snapshot, and kubeconfig are not duplicated
- Failure modes: checksum/download failure, initial API/quorum failure, serialized join failure, token exposure guard, snapshot failure, or kubeconfig/API validation failure
- Verification: `make k3s-install && make k3s-verify`
