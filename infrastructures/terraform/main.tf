resource "arvancloud_iaas_server" "nodes" {
  for_each = local.nodes

  name              = each.key
  availability_zone = var.availability_zone
  flavor_id         = var.flavor_id
  image_id          = var.image_id
  disk_size         = var.disk_size_gb
  key_name          = var.instance_key_pair_name
  security_groups   = [arvancloud_iaas_security_group.k3s.id]

  enable_ipv4         = true
  enable_ipv6         = false
  enable_backup       = false
  ha_enabled          = true
  private_network_ids = []
  dedicated_server_id = ""

  depends_on = [
    arvancloud_iaas_security_group_rule.ssh_from_controller,
    arvancloud_iaas_security_group_rule.kubernetes_api,
    arvancloud_iaas_security_group_rule.nodeport,
  ]

  lifecycle {
    # The provider uses key_name only to inject the bootstrap public key when a
    # server is created. Changing that metadata on healthy K3s/etcd members
    # would cascade into destructive rule churn even though the dedicated key
    # is already authorized. New servers still use instance_key_pair_name;
    # only existing bootstrap-key metadata drift is ignored here.
    ignore_changes = [
      key_name,
    ]

    precondition {
      condition     = length(local.selected_images) == 1
      error_message = "image_id must select exactly one image in the configured availability zone."
    }

    precondition {
      condition     = length(local.selected_ssh_keys) == 1
      error_message = "instance_key_pair_name must select exactly one existing ArvanCloud SSH key pair."
    }
  }
}
