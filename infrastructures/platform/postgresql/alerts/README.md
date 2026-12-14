# PostgreSQL alert rules

`postgresql-rules.yml` defines the eleven Stage CloudNativePG and PostgreSQL alerts. Every rule includes severity, SRE ownership, environment, component, Namespace, cluster, service, summary, description, runbook, dashboard, and panel metadata. Critical cluster alerts inhibit correlated warning alerts through the existing Alertmanager equality contract for component, Namespace, service, and cluster.

