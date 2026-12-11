
resource "azurerm_log_analytics_workspace" "main" {
  name                = "law-devops-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.5

  tags = { environment = var.environment }
}

resource "azurerm_application_insights" "main" {
  name                = "appi-devops-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  workspace_id        = azurerm_log_analytics_workspace.main.id
  application_type    = "web"

  tags = { environment = var.environment }
}

# Who gets notified
resource "azurerm_monitor_action_group" "oncall" {
  name                = "ag-devops-${var.environment}-oncall"
  resource_group_name = var.resource_group_name
  short_name          = "oncall"

  email_receiver {
    name                    = "oncall-email"
    email_address           = var.alert_email
    use_common_alert_schema = true
  }

  tags = { environment = var.environment }
}

# Alert when the smoke test logs SMOKE FAIL
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "smoke_fail" {
  name                    = "alert-smoke-test-failed-${var.environment}"
  resource_group_name     = var.resource_group_name
  location                = var.location
  display_name            = "Smoke test failed (${var.environment})"
  description             = "A service failed its /health smoke test."
  severity                = 1
  enabled                 = true
  scopes                  = [azurerm_log_analytics_workspace.main.id]
  evaluation_frequency    = "PT5M"
  window_duration         = "PT5M"
  auto_mitigation_enabled = true

  criteria {
    query = <<-KQL
      union isfuzzy=true ContainerLogV2, ContainerLog
      | extend Msg = strcat(tostring(column_ifexists("LogMessage", "")), column_ifexists("LogEntry", ""))
      | where Msg has "SMOKE FAIL"
      | project TimeGenerated, Msg
    KQL
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0

    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }

  action {
    action_groups = [azurerm_monitor_action_group.oncall.id]
  }

  tags = { environment = var.environment }
}
