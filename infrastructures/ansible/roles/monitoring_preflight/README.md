# Monitoring preflight role

Runs read-only checks against the Terraform inventory, K3s API, embedded etcd, host capacity, networking, chart endpoint, registry endpoint, and any existing monitoring resources.

- Inputs: inventory groups, K3s variables, kubeconfig, pinned chart metadata, live node facts
- Mutations: none
- Failure boundary: partial or conflicting monitoring state, unavailable platform dependency, insufficient capacity, occupied NodePort, or unavailable artifact endpoint
- Verification: every task reports `changed=0`; recap has no failures or unreachable hosts
