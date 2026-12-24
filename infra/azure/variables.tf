variable "subscription_id" {
  description = "Azure subscription to deploy into (from `az account show --query id -o tsv`)."
  type        = string
}

variable "location" {
  description = "Azure region. Azure for Students subscriptions only allow some regions."
  type        = string
  default     = "francecentral"
}

variable "prefix" {
  description = "Name prefix for every resource."
  type        = string
  default     = "wayfinder"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,15}$", var.prefix))
    error_message = "prefix: 3-16 lower-case letters, digits or dashes."
  }
}

variable "vm_size" {
  description = <<-EOT
    VM size. Standard_B1s (1 vCPU, 1 GiB) is in the Azure free tier for 12 months
    but only fits k3s and Argo CD; the full Wayfinder stack needs about 4 GiB
    (Standard_B2s), which is billed.
  EOT
  type        = string
  default     = "Standard_B1s"
}

variable "admin_username" {
  type    = string
  default = "wayfinder"
}

variable "ssh_public_key" {
  description = "SSH public key for the admin user (the content, not a path)."
  type        = string
}

variable "allowed_cidr" {
  description = "Only this CIDR may reach SSH and the Kubernetes API, e.g. your IP/32."
  type        = string
  validation {
    condition     = can(cidrhost(var.allowed_cidr, 0)) && var.allowed_cidr != "0.0.0.0/0"
    error_message = "allowed_cidr must be a real CIDR and not the whole internet."
  }
}

variable "k3s_version" {
  type    = string
  default = "v1.31.4+k3s1"
}

variable "argocd_version" {
  type    = string
  default = "v2.13.2"
}

variable "os_disk_gb" {
  description = "OS disk size. 30 GiB keeps the disk inside the free 64 GiB P6 allowance."
  type        = number
  default     = 30
}

variable "tags" {
  type    = map(string)
  default = { project = "wayfinder", managed-by = "opentofu" }
}
