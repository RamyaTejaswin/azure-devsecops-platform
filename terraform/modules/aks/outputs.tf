
output "aks_name"           { value = azurerm_kubernetes_cluster.main.name }
output "aks_id"             { value = azurerm_kubernetes_cluster.main.id }
output "kv_csi_object_id" { value = azurerm_kubernetes_cluster.main.key_vault_secrets_provider[0].secret_identity[0].object_id }
output "kv_csi_client_id" { value = azurerm_kubernetes_cluster.main.key_vault_secrets_provider[0].secret_identity[0].client_id }
