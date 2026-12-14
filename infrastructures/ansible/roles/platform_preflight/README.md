# platform_preflight

Purpose: read-only safety checks for each Terraform inventory target. It validates SSH/sudo, Ubuntu 24.04 AMD64, kernel/systemd/cgroup v2, capacity, time, routes/HTTPS, conflicting runtimes, and either a fresh or fully consistent pinned K3s state.

- Targets: `k3s_servers`
- Required variables: inventory `ansible_host`/`ansible_user`, pinned K3s values, capacity limits, and cluster CIDRs
- Mutations: none; every command is explicitly `changed_when: false`
- Idempotency: fresh and healthy installed states both report `changed=0`; partial state fails
- Failure modes: invalid OS/capacity, unreachable host, sudo failure, runtime conflict, CIDR/network failure, or partial K3s state
- Verification: `make ansible-preflight`
