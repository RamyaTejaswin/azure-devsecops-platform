
resource "azurerm_container_registry" "main" {
  name                = "acrramya${var.environment}4082"
  resource_group_name = var.resource_group_name
  location            = var.location
  sku                 = "Basic"
  admin_enabled       = false

  tags = { environment = var.environment }
}
