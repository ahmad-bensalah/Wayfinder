# `tofu test` runs a plan against a mocked azurerm provider, so CI checks the
# module's logic without Azure credentials. It does not prove the plan would be
# accepted by Azure: that needs `tofu plan` with a real login.
mock_provider "azurerm" {
  mock_resource "azurerm_public_ip" {
    defaults = {
      id         = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/wayfinder-rg/providers/Microsoft.Network/publicIPAddresses/wayfinder-ip"
      ip_address = "203.0.113.10"
    }
  }
  mock_resource "azurerm_subnet" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/wayfinder-rg/providers/Microsoft.Network/virtualNetworks/wayfinder-vnet/subnets/nodes" }
  }
  mock_resource "azurerm_network_security_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/wayfinder-rg/providers/Microsoft.Network/networkSecurityGroups/wayfinder-nsg" }
  }
  mock_resource "azurerm_network_interface" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/wayfinder-rg/providers/Microsoft.Network/networkInterfaces/wayfinder-nic" }
  }
  mock_resource "azurerm_resource_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/wayfinder-rg" }
  }
}

variables {
  subscription_id = "00000000-0000-0000-0000-000000000000"
  # Throwaway key generated for this test; its private half was deleted.
  ssh_public_key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFQeRBaqWR+mCdzcONrG0aO+P8qREDCSHNe/9Hit9tP+ wayfinder-test"
  allowed_cidr   = "203.0.113.7/32"
}

run "defaults_stay_in_the_free_tier" {
  command = plan

  assert {
    condition     = azurerm_linux_virtual_machine.this.size == "Standard_B1s"
    error_message = "default VM size must be the free-tier B1s"
  }
  assert {
    condition     = azurerm_linux_virtual_machine.this.os_disk[0].disk_size_gb <= 64
    error_message = "OS disk must fit the free 64 GiB managed disk"
  }
  assert {
    condition     = azurerm_linux_virtual_machine.this.disable_password_authentication
    error_message = "password login must be off"
  }
}

run "only_allowed_cidr_reaches_the_vm" {
  command = plan

  assert {
    condition = alltrue([
      for r in azurerm_network_security_group.this.security_rule :
      r.source_address_prefix == "203.0.113.7/32"
    ])
    error_message = "every inbound rule must be limited to allowed_cidr"
  }
  assert {
    condition     = length(azurerm_network_security_group.this.security_rule) == 2
    error_message = "only SSH and the Kubernetes API are open"
  }
}

run "whole_internet_is_refused" {
  command = plan
  variables {
    allowed_cidr = "0.0.0.0/0"
  }
  expect_failures = [var.allowed_cidr]
}
