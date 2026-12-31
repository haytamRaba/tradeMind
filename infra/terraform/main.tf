data "azurerm_resource_group" "existing" {
  name = var.resource_group_name
}

locals {
  tags = {
    project     = "trademind"
    environment = var.environment
    managed_by  = "terraform"
  }
}

resource "azurerm_container_registry" "trademind" {
  name                = var.registry_name
  resource_group_name = data.azurerm_resource_group.existing.name
  location            = var.location
  sku                 = "Basic"
  tags                = local.tags
}

resource "azurerm_container_app_environment" "trademind" {
  name                = "cae-trademind-${var.environment}"
  resource_group_name = data.azurerm_resource_group.existing.name
  location            = var.location
  tags                = local.tags
}
