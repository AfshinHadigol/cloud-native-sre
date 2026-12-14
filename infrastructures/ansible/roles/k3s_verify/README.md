# k3s_verify

Purpose: read-only verification of nodes, K3s version, embedded etcd, packaged workloads, storage, security boundaries, encryption, and snapshot policy.

- Targets: all `k3s_servers`; cluster queries are delegated to the inventory-selected initial server or Controller
- Required variables: inventory groups, materialized kubeconfig, pinned version, CIDRs, disabled components, and deterministic snapshot name
- Mutations: none; no Kubernetes object, service, or file is changed
- Idempotency: every task reports `changed=0`
- Failure modes: node/readiness/version/address drift, unhealthy etcd or leadership, missing system workload, unexpected namespace/NodePort/storage, encryption failure, or snapshot mismatch
- Verification: `make k3s-verify`
