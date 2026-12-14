resource "arvancloud_iaas_security_group" "k3s" {
  name              = var.security_group_name
  description       = "Shared Security Group for ${var.environment} K3s nodes"
  availability_zone = var.availability_zone
}

resource "arvancloud_iaas_security_group_rule" "ssh_from_controller" {
  security_group_id = arvancloud_iaas_security_group.k3s.id
  direction         = "ingress"
  ether_type        = "IPv4"
  protocol          = "tcp"
  port_range_min    = 22
  port_range_max    = 22
  remote_ip_prefix  = var.controller_cidr
  description       = "SSH from the controller only"
}

resource "arvancloud_iaas_security_group_rule" "ssh_from_controller_egress" {
  for_each = var.controller_egress_cidrs

  security_group_id = arvancloud_iaas_security_group.k3s.id
  direction         = "ingress"
  ether_type        = "IPv4"
  protocol          = "tcp"
  port_range_min    = 22
  port_range_max    = 22
  remote_ip_prefix  = each.value
  description       = "SSH from controller NAT egress"
}

resource "arvancloud_iaas_security_group_rule" "kubernetes_api" {
  for_each = local.kubernetes_api_rules

  security_group_id = arvancloud_iaas_security_group.k3s.id
  direction         = "ingress"
  ether_type        = "IPv4"
  protocol          = "tcp"
  port_range_min    = 6443
  port_range_max    = 6443
  remote_ip_prefix  = each.value
  description       = "Kubernetes API administration"
}

resource "arvancloud_iaas_security_group_rule" "nodeport" {
  for_each = local.nodeport_rules

  security_group_id = arvancloud_iaas_security_group.k3s.id
  direction         = "ingress"
  ether_type        = "IPv4"
  protocol          = each.value.protocol
  port_range_min    = each.value.port
  port_range_max    = each.value.port
  remote_ip_prefix  = each.value.cidr
  description       = each.value.description
}

resource "arvancloud_iaas_security_group_rule" "k3s_internal" {
  for_each = local.k3s_internal_rules

  security_group_id = arvancloud_iaas_security_group.k3s.id
  direction         = "ingress"
  ether_type        = "IPv4"
  protocol          = local.k3s_internal_ports[each.value.port_name].protocol
  port_range_min    = local.k3s_internal_ports[each.value.port_name].min
  port_range_max    = local.k3s_internal_ports[each.value.port_name].max
  remote_ip_prefix  = "${local.public_ipv4_addresses[each.value.node_name]}/32"
  description       = "${local.k3s_internal_ports[each.value.port_name].description} from ${each.value.node_name}"
}
