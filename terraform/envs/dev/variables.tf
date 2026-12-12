
variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus"
}
variable "alert_email" { type = string }

variable "ai_reader_object_id" {
  description = "Object ID of sp-ai-sre-reader (Reader identity for AI SRE tools)"
  type        = string
  default     = "86f83623-0bcf-4e7e-90d5-67e65b16e603"
}
