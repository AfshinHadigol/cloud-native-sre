# Application delivery role

This manually invoked role owns Namespace `ip-country-api`, ServiceAccount `gitlab-app-deployer`, its stable token Secret, a namespace Role and RoleBinding, read-only Registry pull Secret `gitlab-registry-pull`, and the restricted kubeconfig at `.runtime/stage/app-deployer-kubeconfig`.

The Role permits Helm release metadata and namespace-local ConfigMaps, Secrets, Services, runtime ServiceAccounts, Deployments, Jobs, ServiceMonitors and PrometheusRules. Pods, logs, Events, and ReplicaSets are read-only. It grants no Namespace creation, node or storage access, cluster RBAC, CRD, Monitoring Namespace, Database Namespace, CloudNativePG, Terraform, or cloud permission.

The stable kubeconfig contains only the current API endpoint, cluster CA, ServiceAccount bearer token, and context `application-delivery` fixed to `ip-country-api`. It has mode `0600`; its authorized recoverable representation is `APP_DEPLOYER_KUBECONFIG_B64` in the local Stage credential file. The role validates allowed and denied permissions on every execution.

The application Registry credential has only `read_registry`. The role installs the private Registry CA in every K3s node trust store, restarts K3s only when that CA changes, verifies trusted TLS from each node, verifies the Registry Bearer flow with pull scope, reconciles the dockerconfig Secret without displaying its body, and creates no application workload.
