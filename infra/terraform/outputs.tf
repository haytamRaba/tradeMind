output "registry_login_server" {
  value = azurerm_container_registry.trademind.login_server
}

output "container_app_environment_id" {
  value = azurerm_container_app_environment.trademind.id
}

output "resource_group_name" {
  value = data.azurerm_resource_group.existing.name
}
