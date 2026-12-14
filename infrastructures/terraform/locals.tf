locals {
  nodes = {
    for index in range(var.instance_count) :
    format("%s-%02d", var.instance_name_prefix, index + 1) => {
      ordinal        = index + 1
      initial_server = index == 0
    }
  }

  initial_server_name = sort(keys(local.nodes))[0]

  selected_images = [
    for image in data.arvancloud_iaas_images.stage.images : image
    if image.id == var.image_id
  ]

  selected_ssh_keys = [
    for key in data.arvancloud_iaas_ssh_keys.stage.ssh_keys : key
    if key.name == var.instance_key_pair_name
  ]

  discovered_nodes = {
    for node_name, managed in arvancloud_iaas_server.nodes : node_name => one([
      for discovered in data.arvancloud_iaas_servers.stage.servers : discovered
      if discovered.id == managed.id
    ])
  }

  public_ipv4_addresses = {
    for node_name, discovered in local.discovered_nodes : node_name => one([
      for address in discovered.ipv4_addresses : address.ip
      if address.is_public
    ])
  }

  k3s_internal_ports = {
    kubernetes_api = { protocol = "tcp", min = 6443, max = 6443, description = "K3s supervisor and Kubernetes API" }
    etcd           = { protocol = "tcp", min = 2379, max = 2380, description = "Embedded etcd client and peer traffic" }
    etcd_metrics   = { protocol = "tcp", min = 2381, max = 2381, description = "Embedded etcd metrics between nodes" }
    kubelet        = { protocol = "tcp", min = 10250, max = 10250, description = "Kubelet API and metrics" }
    flannel_vxlan  = { protocol = "udp", min = 8472, max = 8472, description = "Flannel VXLAN between nodes" }
  }

  k3s_internal_rules = {
    for pair in setproduct(keys(local.nodes), keys(local.k3s_internal_ports)) :
    "${pair[0]}:${pair[1]}" => {
      node_name = pair[0]
      port_name = pair[1]
    }
  }

  kubernetes_api_rules = {
    for cidr in var.kubernetes_api_access_cidrs : cidr => cidr
  }

  enabled_nodeports = {
    for name, rule in var.nodeport_exposures : name => rule if rule.enabled
  }

  nodeport_rules = merge({}, [
    for name, rule in local.enabled_nodeports : {
      for cidr in rule.source_cidrs : "${name}:${cidr}" => {
        name        = name
        cidr        = cidr
        port        = rule.port
        protocol    = lower(rule.protocol)
        description = rule.description
      }
    }
  ]...)

  inventory_path         = abspath("${path.module}/../.runtime/${var.environment}/hosts.ini")
  runtime_private_key    = abspath("${path.module}/../.runtime/${var.environment}/id_rsa")
  kubernetes_api_address = local.public_ipv4_addresses[local.initial_server_name]
}
