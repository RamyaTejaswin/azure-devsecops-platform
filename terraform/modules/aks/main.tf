
resource "azurerm_kubernetes_cluster" "main" {
  name                = "aks-devops-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  dns_prefix          = "aks-devops-${var.environment}"
  oidc_issuer_enabled = true

  default_node_pool {
    name           = "system"
    node_count     = 1
    vm_size        = "Standard_D2als_v7"
    vnet_subnet_id = var.subnet_id
    upgrade_settings {
      max_surge = "10%"
    }
  }

  identity {
    type = "SystemAssigned"
  }

  oms_agent {
    log_analytics_workspace_id = var.log_analytics_id
  }

  key_vault_secrets_provider {
    secret_rotation_enabled = true
  }
  network_profile {
    service_cidr   = "10.100.0.0/16"
    dns_service_ip = "10.100.0.10"
    network_plugin = "azure"
    network_policy = "azure"
  }

  tags = { environment = var.environment }
}

resource "azurerm_role_assignment" "aks_acr" {
  principal_id                     = azurerm_kubernetes_cluster.main.kubelet_identity[0].object_id
  role_definition_name             = "AcrPull"
  scope                            = var.acr_id
  skip_service_principal_aad_check = true
}
