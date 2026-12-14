# PostgreSQL preflight role

This read-only role validates the three-node K3s and embedded-etcd health, monitoring discovery, live CPU, memory and disk headroom, the `local-path` storage contract, absence of public PostgreSQL exposure, and consistency of any installed CloudNativePG resources. A successful run reports `changed=0`.
