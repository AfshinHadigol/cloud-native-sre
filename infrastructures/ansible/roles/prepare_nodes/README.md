# prepare_nodes

Purpose: minimal operating-system preparation required by K3s.

- Targets: `k3s_servers` with privilege escalation
- Required variables: `prepare_nodes_packages`, directory contract, inventory hostname, and capacity minimums
- Mutations: hostname/hosts entry, minimal packages, swap state, module/sysctl files, loaded modules, and K3s directories
- Idempotency: package/file/module/sysctl tasks converge; the second run reports `changed=0`
- Failure modes: package failure, insufficient disk, unsynchronized time, active swap, or unapplied module/sysctl contract
- Verification: `make ansible-prepare`
