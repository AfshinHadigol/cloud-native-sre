output "nodes" {
  value = {
    for node_name, managed in arvancloud_iaas_server.nodes : node_name => {
      id                = managed.id
      name              = managed.name
      status            = local.discovered_nodes[node_name].status
      public_ipv4       = local.public_ipv4_addresses[node_name]
      image_id          = var.image_id
      flavor_id         = var.flavor_id
      disk_size_gb      = var.disk_size_gb
      region            = var.region
      availability_zone = var.availability_zone
      initial_server    = local.nodes[node_name].initial_server
    }
  }
}

output "node_names" {
  value = sort(keys(local.nodes))
}

output "node_ids" {
  value = { for node_name, node in arvancloud_iaas_server.nodes : node_name => node.id }
}

output "public_ipv4_addresses" {
  value = local.public_ipv4_addresses
}

output "initial_server" {
  value = {
    name        = local.initial_server_name
    public_ipv4 = local.public_ipv4_addresses[local.initial_server_name]
  }
}

output "security_group_id" {
  value = arvancloud_iaas_security_group.k3s.id
}

output "controller_ssh_cidrs" {
  value = sort(tolist(setunion(toset([var.controller_cidr]), var.controller_egress_cidrs)))
}

output "enabled_nodeport_rules" {
  value = local.nodeport_rules
}

output "ansible_inventory_path" {
  value = local_file.ansible_inventory.filename
}

output "kubernetes_api_candidate_endpoint" {
  value = "https://${local.kubernetes_api_address}:6443"
}
