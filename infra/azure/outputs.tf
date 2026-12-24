output "public_ip" {
  value = azurerm_public_ip.this.ip_address
}

output "ssh" {
  value = "ssh ${var.admin_username}@${azurerm_public_ip.this.ip_address}"
}

output "kubeconfig" {
  description = "Copy the k3s kubeconfig and point it at the public IP."
  value       = "ssh ${var.admin_username}@${azurerm_public_ip.this.ip_address} sudo cat /etc/rancher/k3s/k3s.yaml | sed 's/127.0.0.1/${azurerm_public_ip.this.ip_address}/' > wayfinder-azure.kubeconfig"
}
