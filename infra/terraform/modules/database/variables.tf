variable "name_prefix" {
  description = "Resource naming prefix."
  type        = string
}

variable "private_db_subnet_ids" {
  description = "Two Private DB Subnet IDs (AZ1a & AZ1b)."
  type        = list(string)
}

variable "rds_security_group_id" {
  description = "Security Group ID allowing port 5432 strictly from EC2 backend SG."
  type        = string
}

variable "kms_key_arn" {
  description = "Customer Managed KMS Key ARN encrypting RDS storage and snapshots."
  type        = string
}

variable "sns_alerts_topic_arn" {
  description = "SNS Topic ARN receiving RDS failover and availability alerts."
  type        = string
}

variable "db_name" {
  description = "Initial PostgreSQL database name."
  type        = string
  default     = "smartregression_product"
}

variable "db_master_username" {
  description = "Master username for Alembic forward-only migrations."
  type        = string
  default     = "sr_migration_admin"
}

variable "db_master_password" {
  description = "Master password generated in Secrets Manager."
  type        = string
  sensitive   = true
}

variable "engine_version" {
  description = "Amazon RDS PostgreSQL 17 engine version."
  type        = string
  default     = "17.12"
}

variable "instance_class" {
  description = "RDS instance class (default db.t4g.micro matching cost estimate)."
  type        = string
  default     = "db.t4g.micro"
}

variable "allocated_storage" {
  description = "Initial gp3 storage in GiB."
  type        = number
  default     = 20
}

variable "max_allocated_storage" {
  description = "Maximum autoscaled gp3 storage in GiB."
  type        = number
  default     = 60
}

variable "enable_multi_az_rds" {
  description = "Set true (default) for Multi-AZ Primary + Standby RDS matching the architecture diagram; false for dev savings."
  type        = bool
  default     = true
}

variable "backup_retention_days" {
  description = "Automated RDS backup retention in days."
  type        = number
  default     = 7
}

variable "deletion_protection" {
  description = "Prevent accidental RDS deletion in production."
  type        = bool
  default     = true
}

variable "skip_final_snapshot" {
  description = "Set true only in disposable test environments; false in production."
  type        = bool
  default     = false
}
