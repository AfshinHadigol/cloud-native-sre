# Container image assessment

**Historical runtime security assessment.** Trivy 0.77.0 scanned 27 Linux/amd64 image targets on 2026-12-14 using vulnerability database schema 2, updated at 13:06 UTC. The inventory includes the actual local demo images, CI images, rendered Helm operands, operator-managed monitoring images and K3s release images. The K3s list includes its optional bundled Traefik and ServiceLB images, which this project disables.

Counts are unique vulnerability ID, package and installed-version tuples within each image. Images can share packages and findings. The configuration ID identifies the scanned platform image even when a tag can move. A reported fixed version is an update lead, and does not establish that an updated image has been tested. Scanner severity does not establish runtime reachability.

| Image or configured reference | Image configuration ID | Critical | High | Critical/High with fix listed |
| --- | --- | ---: | ---: | ---: |
| `Local demo PostgreSQL 16` | `sha256:a026aff735540e5492c2ac4a782edd7dffa9b3b816dbda710d63b7a84f2c9b82` | 2 | 102 | 38 |
| `Locally built IP Country API` | `sha256:5b0352f2133ecacb4890fef4ecc77f199a2ad88cc3776cabb2dec3b12ccc718e` | 5 | 97 | 31 |
| `docker.io/grafana/grafana:13.0.1` | `sha256:da9910ab9d4c6917b7786e7188b612e1f5ae799886697379248d4003c4701137` | 6 | 140 | 144 |
| `docker.io/library/busybox:1.37.0` | `sha256:30ecbe1509090b38ef3260f3609d64d8261230464eaa4d235901db496e9647fb` | 0 | 0 | 0 |
| `docker.io/library/docker:29.6.2-cli@sha256:feb2d49bd65f274b3e4b4620beabe2f4691e5287e496da9fbc9830ed5f780676` | `sha256:f839212d15ae1a4c26fc780c582af4890d7f4e4fe76848f5c493e689a6d1dd85` | 7 | 95 | 100 |
| `docker.io/library/postgres:18.4-bookworm@sha256:16fa100a3a6e92c0556632870455e7f8c6f3df5cefddd67d6b95292732bd7ff0` | `sha256:0a314d409a9633cff4f89dc18482262625c0ee78cb1aa2ff8e47bc6da0251e1b` | 16 | 147 | 81 |
| `docker.io/rancher/klipper-helm:v0.11.1-build20260615` | `sha256:e0e34c2c9f8ab01e31b463de1d40cdd12d9dd1691900213adedf776deac7bce5` | 0 | 42 | 42 |
| `docker.io/rancher/klipper-lb:v0.4.17` | `sha256:eaa1212a2b4569c811bfa0ad5708428703ad3120a6dbae3b4353ec3cb36f36d2` | 0 | 4 | 4 |
| `docker.io/rancher/local-path-provisioner:v0.0.36` | `sha256:9254fb81aa65831cce153dfdf883805d40157b78ccec0c10fd82c499113fd1de` | 0 | 40 | 40 |
| `docker.io/rancher/mirrored-coredns-coredns:1.14.4` | `sha256:2d7e26c3f9329b4c215a021319dd53cb58addd2302295b4efa5f6e10b163d090` | 0 | 40 | 40 |
| `docker.io/rancher/mirrored-library-busybox:1.37.0` | `sha256:ff7a7936e9306ce4a789cf5523922da5e585dc1216e400efb3b6872a5137ee6b` | 0 | 0 | 0 |
| `docker.io/rancher/mirrored-library-traefik:3.7.4` | `sha256:f66893ac132535099f7ef6c40ca1636f6a89f2c373c0eef28dd84537928ec0b6` | 2 | 49 | 51 |
| `docker.io/rancher/mirrored-metrics-server:v0.8.1` | `sha256:e76b3f3568b7f440dfd477c1d6de638d7769ba34c93eef999dee418eb72bc0e3` | 2 | 49 | 51 |
| `docker.io/rancher/mirrored-pause:3.6` | `sha256:6270bb605e12e581514ada5fd5b3216f727db55dc87d5889c790e4c760683fee` | 0 | 0 | 0 |
| `ghcr.io/cloudnative-pg/cloudnative-pg:1.30.0` | `sha256:534de67cf62da3fb91c3a686520e233b031b8ef31c12ff18c60737d7e371e234` | 0 | 22 | 22 |
| `ghcr.io/cloudnative-pg/cloudnative-pg:1.30.0@sha256:a2701eb97cdd2a34b1fdb2cb51987f544b706e40bec72ae7146cd8580efefebb` | `sha256:534de67cf62da3fb91c3a686520e233b031b8ef31c12ff18c60737d7e371e234` | 0 | 22 | 22 |
| `ghcr.io/cloudnative-pg/postgresql:18.4-system-trixie@sha256:1e6adb18ff3d5a538ff8fcc422c47652cc3b2cc133d5c87b6fd306660f36ffe9` | `sha256:07637f3caffe144e228caaaf345ea368ae88883c8d4bf77e88d5e184c76fa884` | 15 | 241 | 166 |
| `ghcr.io/jkroepke/kube-webhook-certgen:1.8.2` | `sha256:03d37bcfdf27a14eb883552aaa5859b5ef1b3f04a0e71c120839415a766eff72` | 0 | 29 | 29 |
| `m.daocloud.io/quay.io/prometheus-operator/prometheus-config-reloader:v0.90.1` | `sha256:3c42150f1c1858032929840461c7effa6b90ab02c913b6486ded8e7e2bc86f2d` | 0 | 44 | 44 |
| `m.daocloud.io/quay.io/prometheus-operator/prometheus-operator:v0.90.1` | `sha256:fe6b66ae8d5fa23be388403d3244ea6a8d4095e411ebfb9cfa44ca59814b88bc` | 0 | 34 | 34 |
| `m.daocloud.io/quay.io/prometheus/alertmanager:v0.32.1` | `sha256:6519630d2dcc96a94f82e6e6fea153cfd87de0f97a95230bf713946a0756d97f` | 0 | 46 | 46 |
| `m.daocloud.io/quay.io/prometheus/node-exporter:v1.11.1-distroless` | `sha256:e74b80806e1daa4c22802b8088c218cb5565776543f94a715b6ae6b803e7425c` | 0 | 43 | 43 |
| `m.daocloud.io/quay.io/prometheus/prometheus:v3.11.3-distroless` | `sha256:a4390801cacf74c487229e6983e55cd0ec6628abd79276b9320f361965976a6f` | 0 | 49 | 47 |
| `m.daocloud.io/registry.k8s.io/kube-state-metrics/kube-state-metrics:v2.18.0` | `sha256:712edf01231297306d3fe4c832e1a51a2eac7c6d72318c16c89571f2f2e85715` | 2 | 49 | 51 |
| `public.ecr.aws/docker/library/alpine:3.23.3@sha256:59855d3dceb3ae53991193bd03301e082b2a7faa56a514b03527ae0ec2ce3a95` | `sha256:a40c03cbb81c59bfb0e0887ab0b1859727075da7b9cc576a1cec2c771f38c5fb` | 2 | 25 | 27 |
| `public.ecr.aws/docker/library/python:3.12.13-slim-bookworm@sha256:72d3d75f2639ab82b34b29390ad3d6e0827c775befee94edda8e9976818f488d` | `sha256:a1e028236d55ab8a2ec45d7c693137b5adb5d230baecdbae4f9f75cf51b6ce66` | 5 | 97 | 31 |
| `quay.io/kiwigrid/k8s-sidecar:2.7.1` | `sha256:ec5ce6059da95777f244dc4d6c49cd3fda786f1bae5d9e7956c1f394ad998c21` | 3 | 47 | 50 |

## Historical findings and scope

- **Application image.** The Critical findings are in Debian packages: three in `perl-base` with a fixed Bookworm package listed, and two in `libsqlite3-0` and `zlib1g` without a fixed package version in the scan.
- **Database images.** The demo, CI and CloudNativePG PostgreSQL images have Critical findings in OS or bundled packages.
- **Infrastructure and CI images.** The scan recorded Critical or fix-available High findings in monitoring, bundled K3s components and CI tools. The table includes components disabled in the documented deployment.
- **Scope.** The scan covered the listed amd64 images and the publicly obtained inputs. Historical private GitLab registry images and live workload digests were unavailable. Results do not cover the host OS, other architectures, or upstream images outside this inventory.

These findings describe the images as scanned in December 2026. The portfolio export contains source, documentation and validation evidence. Runtime use or image distribution requires a separate security review.
