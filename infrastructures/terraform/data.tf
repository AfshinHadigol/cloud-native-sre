data "arvancloud_iaas_images" "stage" {
  availability_zone = var.availability_zone
  image_type        = "distributions"
}

data "arvancloud_iaas_ssh_keys" "stage" {
  availability_zone = var.availability_zone
}

data "arvancloud_iaas_security_groups" "stage" {
  availability_zone = var.availability_zone
}

data "arvancloud_iaas_servers" "stage" {
  availability_zone = var.availability_zone

  depends_on = [arvancloud_iaas_server.nodes]
}
