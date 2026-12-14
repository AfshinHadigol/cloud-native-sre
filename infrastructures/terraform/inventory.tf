resource "local_file" "ansible_inventory" {
  filename             = local.inventory_path
  file_permission      = "0600"
  directory_permission = "0700"
  content = templatefile("${path.module}/inventory.tftpl", {
    node_names            = sort(keys(local.public_ipv4_addresses))
    public_ipv4_addresses = local.public_ipv4_addresses
    initial_server_name   = local.initial_server_name
    ansible_user          = var.ansible_user
    ssh_private_key_file  = local.runtime_private_key
    pod_cidr              = var.pod_cidr
    service_cidr          = var.service_cidr
  })
}
