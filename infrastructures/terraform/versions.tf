terraform {
  required_version = ">= 1.15.0, < 1.16.0"

  backend "local" {
    path = "../.runtime/stage/state/terraform.tfstate"
  }

  required_providers {
    arvancloud = {
      source  = "terraform.arvancloud.ir/arvancloud/arvancloud"
      version = "= 0.4.0"
    }

    local = {
      source  = "hashicorp/local"
      version = "= 2.9.0"
    }
  }
}
