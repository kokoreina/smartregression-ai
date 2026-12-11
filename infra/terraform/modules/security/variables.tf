variable "name_prefix" {
  description = "Resource naming prefix (e.g. smartregression-prod)."
  type        = string
}

variable "environment" {
  description = "Deployment environment label (e.g. prod, staging)."
  type        = string
}

variable "db_name" {
  description = "PostgreSQL database name."
  type        = string
  default     = "smartregression_product"
}

variable "db_master_username" {
  description = "Master username for RDS migrations."
  type        = string
  default     = "sr_migration_admin"
}

variable "db_runtime_username" {
  description = "Least-privilege PostgreSQL runtime role matching runtime_grants.py."
  type        = string
  default     = "smartregression_web_runtime"
}

variable "log_retention_days" {
  description = "CloudWatch Log Group retention period in days."
  type        = number
  default     = 30
}

variable "alert_email" {
  description = "Operator email address subscribed to the Amazon SNS alerts topic."
  type        = string
  default     = ""
}
