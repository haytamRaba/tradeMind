output "public_ip" {
  description = "Public IP of the Docker host"
  value       = azurerm_public_ip.main.ip_address
}

output "api_url" {
  description = "FastAPI base URL"
  value       = "http://${azurerm_public_ip.main.ip_address}:8000"
}

output "streamlit_url" {
  description = "Streamlit dashboard URL"
  value       = "http://${azurerm_public_ip.main.ip_address}:8501"
}

output "ssh_command" {
  description = "SSH command"
  value       = "ssh ${var.admin_username}@${azurerm_public_ip.main.ip_address}"
}
