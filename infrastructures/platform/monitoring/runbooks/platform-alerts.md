# Platform alert runbooks

Run diagnostics from Controller with `.runtime/stage/kubeconfig`. Start with `make monitoring-verify`; never expose Prometheus or Alertmanager publicly and never restart multiple etcd members together. Escalate immediately when user-facing requests fail, quorum is at risk, or the condition remains after the stated mitigation.

## KubernetesAPIServerHigh5xx

- Meaning and impact: more than 5% of Kubernetes API requests are 5xx after at least 100 requests in five minutes; controllers and deployments may fail.
- Expression and timing: five-minute 5xx/request ratio `> 0.05`, traffic gate `>= 100`, `for: 5m`, severity `warning`.
- First diagnostics: `kubectl --kubeconfig .runtime/stage/kubeconfig get --raw /readyz?verbose`; inspect `kube-system` events and K3s logs on the affected server.
- Dashboard: `k8s-apiserver`, panel `Error rate`.
- Mitigation and escalation: isolate failing verbs/resources, restore webhook or etcd health, and avoid broad restarts. Escalate for continued 5xx responses or any API availability loss.

## KubernetesAPIServerHighLatency

- Meaning and impact: p99 non-streaming API latency exceeds one second after 100 requests; reconciliation and release operations slow or time out.
- Expression and timing: p99 of requests excluding `WATCH|CONNECT` `> 1s`, five-minute traffic gate `>= 100`, `for: 10m`, severity `warning`.
- First diagnostics: inspect `k8s-apiserver` latency by verb/resource, `kubectl ... get --raw /readyz?verbose`, node load, webhook latency, and etcd fsync/commit latency.
- Dashboard: `k8s-apiserver`, panel `Request p99 latency`.
- Mitigation and escalation: remove the identified webhook/storage bottleneck without changing API topology. Escalate when latency blocks controllers or remains above threshold.

## CoreDNSErrorRatioHigh

- Meaning and impact: SERVFAIL/REFUSED exceeds 5% after 50 DNS responses; Pods may not resolve Services or external dependencies.
- Expression and timing: actionable response ratio `> 0.05`, traffic gate `>= 50` in five minutes, `for: 5m`, severity `warning`; NXDOMAIN is excluded.
- First diagnostics: `kubectl --kubeconfig .runtime/stage/kubeconfig -n kube-system get pod,svc -l k8s-app=kube-dns`; inspect CoreDNS logs, Corefile, Kubernetes API connectivity, and upstream resolvers.
- Dashboard: `coredns-k3s`, panel `DNS error rate`.
- Mitigation and escalation: restore the failing upstream or configuration and confirm successful in-cluster lookups. Escalate if Service discovery is broadly unavailable.

## PrometheusStorageAlmostFull

- Meaning and impact: the Prometheus PVC is above 85%; ingestion may stop when storage fills.
- Expression and timing: used/capacity ratio `> 0.85`, `for: 15m`, severity `warning`.
- First diagnostics: `kubectl --kubeconfig .runtime/stage/kubeconfig -n monitoring get pvc`; inspect `k8s-pv` utilization, active-series growth, and retention.
- Dashboard: `k8s-pv`, panel `Prometheus storage utilization`.
- Mitigation and escalation: reduce unintended cardinality or increase the Ansible-owned storage setting through normal reconciliation; do not delete the PVC. Escalate at continued growth or 90% utilization.

## K3sEtcdMemberDown

- Meaning and impact: one `k3s-etcd` scrape target is unavailable; redundancy is reduced and another failure can threaten quorum.
- Expression and timing: `up{job="k3s-etcd"} == 0`, `for: 2m`, severity `critical`.
- First diagnostics: `make k3s-verify`; inspect the affected node’s K3s service, ports 2379/2380/2381, disk latency, and member health.
- Dashboard: `etcd-cluster`, panel `Members UP`.
- Mitigation and escalation: recover one member while keeping two voters healthy. Escalate immediately if a second voter degrades or the member cannot rejoin.

## K3sEtcdNoLeader

- Meaning and impact: no member reports leadership; Kubernetes writes and reconciliation are unavailable.
- Expression and timing: leader sum `< 1`, `for: 1m`, severity `critical`.
- First diagnostics: `make k3s-verify`; inspect all three K3s services, member connectivity, disk health, and quorum without changing members.
- Dashboard: `etcd-cluster`, panel `Leader count`.
- Mitigation and escalation: avoid simultaneous restarts and restore network/member health. Escalate immediately; use the documented K3s snapshot only when live quorum recovery is impossible.

## K3sEtcdHighFsyncDuration

- Meaning and impact: p99 WAL fsync exceeds 100 ms; API writes and elections may become unstable.
- Expression and timing: five-minute p99 fsync `> 0.1s`, `for: 10m`, severity `warning`.
- First diagnostics: inspect `etcd-cluster`, node filesystem utilization, I/O latency, snapshot activity, and noisy workloads.
- Dashboard: `etcd-cluster`, panel `WAL fsync p99`.
- Mitigation and escalation: remove competing disk pressure while preserving datastore files and quorum. Escalate when latency causes API errors or leader churn.

## K3sEtcdDatabaseSizeHigh

- Meaning and impact: the largest embedded-etcd database exceeds 1 GiB; compaction pressure and disk latency risk increase.
- Expression and timing: maximum database size `> 1073741824` bytes, `for: 15m`, severity `warning`.
- First diagnostics: inspect `etcd-cluster`, Kubernetes object/event growth, database size across members, and compaction status.
- Dashboard: `etcd-cluster`, panel `Database size`.
- Mitigation and escalation: remove the source of object churn and confirm a valid snapshot before datastore maintenance. Escalate for sustained growth or compaction failure.
