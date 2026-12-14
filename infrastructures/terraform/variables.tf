variable "arvan_api_token" {
  description = "ArvanCloud API token for the selected environment."
  type        = string
  sensitive   = true
}

variable "environment" {
  description = "Short environment name."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,15}$", var.environment))
    error_message = "environment must be a lowercase hostname-safe name of 2-16 characters."
  }
}

variable "instance_name_prefix" {
  description = "Hostname-safe prefix used for every generated node."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", var.instance_name_prefix)) && length(var.instance_name_prefix) <= 50
    error_message = "instance_name_prefix must be lowercase, hostname-safe, and at most 50 characters."
  }
}

variable "instance_count" {
  description = "Number of Stage machines."
  type        = number

  validation {
    condition     = floor(var.instance_count) == var.instance_count && var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count must be an integer from 1 through 20."
  }
}

variable "region" {
  description = "ArvanCloud region code."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.region))
    error_message = "region must be a valid ArvanCloud region code."
  }
}

variable "availability_zone" {
  description = "ArvanCloud availability-zone code."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.availability_zone))
    error_message = "availability_zone must be a valid ArvanCloud availability-zone code."
  }
}

variable "image_id" {
  description = "Proven Ubuntu image ID."
  type        = string
}

variable "flavor_id" {
  description = "Proven ArvanCloud flavor ID."
  type        = string
}

variable "disk_size_gb" {
  description = "Boot disk size in GiB."
  type        = number

  validation {
    condition     = floor(var.disk_size_gb) == var.disk_size_gb && var.disk_size_gb >= 40
    error_message = "disk_size_gb must be an integer of at least 40 GiB."
  }
}

variable "instance_key_pair_name" {
  description = "Existing ArvanCloud SSH key pair used to bootstrap new instances."
  type        = string

  validation {
    condition     = length(trimspace(var.instance_key_pair_name)) > 0
    error_message = "instance_key_pair_name must not be empty."
  }
}

variable "security_group_name" {
  description = "Name for the shared Stage K3s Security Group."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", var.security_group_name))
    error_message = "security_group_name must be lowercase and hostname-safe."
  }
}

variable "ansible_user" {
  description = "SSH user for generated Ansible targets."
  type        = string

  validation {
    condition     = can(regex("^[a-z_][a-z0-9_-]*$", var.ansible_user))
    error_message = "ansible_user must be a valid Linux user name."
  }
}

variable "controller_cidr" {
  description = "Controller management CIDR allowed to reach SSH."
  type        = string

  validation {
    condition     = can(cidrhost(var.controller_cidr, 0)) && var.controller_cidr != "0.0.0.0/0"
    error_message = "controller_cidr must be a valid restricted CIDR."
  }
}

variable "controller_egress_cidrs" {
  description = "Additional restricted controller NAT egress CIDRs allowed to reach SSH."
  type        = set(string)
  default     = []

  validation {
    condition     = alltrue([for cidr in var.controller_egress_cidrs : can(cidrhost(cidr, 0)) && cidr != "0.0.0.0/0"])
    error_message = "controller_egress_cidrs must contain only valid restricted CIDRs."
  }
}

variable "pod_cidr" {
  description = "Future K3s pod CIDR recorded in the inventory."
  type        = string

  validation {
    condition     = can(cidrhost(var.pod_cidr, 0))
    error_message = "pod_cidr must be a valid CIDR."
  }
}

variable "service_cidr" {
  description = "Future K3s service CIDR recorded in the inventory."
  type        = string

  validation {
    condition     = can(cidrhost(var.service_cidr, 0))
    error_message = "service_cidr must be a valid CIDR."
  }
}

variable "kubernetes_api_access_cidrs" {
  description = "CIDRs allowed to reach the future Kubernetes API."
  type        = set(string)

  validation {
    condition     = length(var.kubernetes_api_access_cidrs) > 0 && alltrue([for cidr in var.kubernetes_api_access_cidrs : can(cidrhost(cidr, 0))])
    error_message = "kubernetes_api_access_cidrs must contain valid CIDRs."
  }
}

variable "nodeport_exposures" {
  description = "Optional typed NodePort ingress rules."
  type = map(object({
    enabled      = bool
    port         = number
    protocol     = string
    source_cidrs = set(string)
    description  = string
  }))
  default = {}

  validation {
    condition     = alltrue([for rule in values(var.nodeport_exposures) : floor(rule.port) == rule.port && rule.port >= 30000 && rule.port <= 32767])
    error_message = "Every NodePort must be an integer in 30000-32767."
  }

  validation {
    condition     = alltrue([for rule in values(var.nodeport_exposures) : contains(["tcp", "udp"], lower(rule.protocol))])
    error_message = "Every NodePort protocol must be tcp or udp."
  }

  validation {
    condition     = alltrue([for rule in values(var.nodeport_exposures) : !rule.enabled || (length(rule.source_cidrs) > 0 && alltrue([for cidr in rule.source_cidrs : can(cidrhost(cidr, 0))]))])
    error_message = "Every enabled NodePort must contain only valid source CIDRs."
  }

  validation {
    condition     = length(distinct([for rule in values(var.nodeport_exposures) : "${lower(rule.protocol)}:${rule.port}" if rule.enabled])) == length([for rule in values(var.nodeport_exposures) : rule if rule.enabled])
    error_message = "Enabled NodePort protocol/port pairs must be unique."
  }
}
