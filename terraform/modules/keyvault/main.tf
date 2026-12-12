data "azurerm_client_config" "current" {}

resource "azurerm_key_vault" "main" {
  name                = "kv-ramya-${var.environment}-4082"
  location            = var.location
  resource_group_name = var.resource_group_name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  sku_name            = "standard"

  # Your login (Terraform / CLI): manage secrets, including recovering deleted ones
  access_policy {
    tenant_id          = data.azurerm_client_config.current.tenant_id
    object_id          = data.azurerm_client_config.current.object_id
    secret_permissions = ["Get", "List", "Set", "Delete", "Recover"]
  }

  # AKS Key Vault CSI driver identity: read-only
  access_policy {
    tenant_id          = data.azurerm_client_config.current.tenant_id
    object_id          = var.csi_object_id
    secret_permissions = ["Get"]
  }

  # AI SRE tools (Reader identity): may list secret NAMES only, never values
  access_policy {
    tenant_id          = data.azurerm_client_config.current.tenant_id
    object_id          = var.ai_reader_object_id
    secret_permissions = ["List"]
  }

  tags = { environment = var.environment }
}
