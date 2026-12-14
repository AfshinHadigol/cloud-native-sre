# CloudNativePG Operator role

This role installs CloudNativePG Chart `0.29.0` with AppVersion `1.30.0` through the K3s Helm Controller. The chart package SHA-256 and multi-architecture operator image digest are pinned, the CRD capabilities are checked from that package, and the native operator PodMonitor is required to become healthy.
