variable "name_prefix" {
  description = "Resource naming prefix."
  type        = string
}

variable "vpc_id" {
  description = "VPC ID."
  type        = string
}

variable "vpc_cidr" {
  description = "VPC CIDR trusted by uvicorn --forwarded-allow-ips."
  type        = string
}

variable "public_subnet_ids" {
  description = "Public subnet IDs hosting the ALB."
  type        = list(string)
}

variable "private_app_subnet_ids" {
  description = "Private app subnet IDs hosting the EC2 Auto Scaling Group."
  type        = list(string)
}

variable "alb_security_group_id" {
  description = "Security Group ID for the ALB."
  type        = string
}

variable "ec2_security_group_id" {
  description = "Security Group ID for the EC2 backend instances."
  type        = string
}

variable "ec2_instance_profile_name" {
  description = "IAM Instance Profile name granting Secrets Manager, KMS, ECR, CloudWatch & SSM permissions."
  type        = string
}

variable "kms_key_arn" {
  description = "Customer Managed KMS Key ARN encrypting ECR and EC2 EBS volumes."
  type        = string
}

variable "db_secret_arn" {
  description = "Secrets Manager ARN storing RDS master & runtime credentials."
  type        = string
}

variable "app_secret_arn" {
  description = "Secrets Manager ARN storing CSRF, OAuth, SMTP, and NVIDIA/Gemini keys."
  type        = string
}

variable "origin_verify_header_value" {
  description = "Shared X-Origin-Verify secret header required on ALB listener rules."
  type        = string
  sensitive   = true
}

variable "rds_instance_id" {
  description = "RDS DB instance identifier for CloudWatch Alarms and Dashboard."
  type        = string
}

variable "rds_address" {
  description = "RDS hostname."
  type        = string
}

variable "rds_port" {
  description = "RDS port."
  type        = number
  default     = 5432
}

variable "rds_db_name" {
  description = "RDS database name."
  type        = string
}

variable "backend_log_group_name" {
  description = "CloudWatch Log Group name for backend containers."
  type        = string
}

variable "worker_log_group_name" {
  description = "CloudWatch Log Group name for repository_sync worker containers."
  type        = string
}

variable "sns_alerts_topic_arn" {
  description = "Amazon SNS Topic ARN receiving CloudWatch Alarm notifications."
  type        = string
}

variable "enable_custom_domain" {
  description = "True to provision ACM (ap-southeast-1) + HTTPS 443 ALB listener + Route 53 alb.<domain> record."
  type        = bool
  default     = true
}

variable "domain_name" {
  description = "Primary application domain (e.g. app.smartregression.io)."
  type        = string
  default     = ""
}

variable "route53_zone_id" {
  description = "Route 53 Hosted Zone ID for ACM DNS validation and alb.<domain> ALIAS record."
  type        = string
  default     = ""
}

variable "frontend_origin" {
  description = "Exact HTTPS frontend origin passed to SMARTREGRESSION_FRONTEND_ORIGIN (no trailing slash)."
  type        = string
}

variable "backend_port" {
  description = "FastAPI / Uvicorn listening port."
  type        = number
  default     = 8000
}

variable "instance_type" {
  description = "EC2 instance type (default t3.small matching cost estimate)."
  type        = string
  default     = "t3.small"
}

variable "asg_min_size" {
  description = "Minimum EC2 instances across 2 AZs."
  type        = number
  default     = 2
}

variable "asg_desired_capacity" {
  description = "Desired EC2 instances across 2 AZs."
  type        = number
  default     = 2
}

variable "asg_max_size" {
  description = "Maximum EC2 instances during autoscaling."
  type        = number
  default     = 4
}

variable "backend_image_tag" {
  description = "Backend container image tag in Amazon ECR."
  type        = string
  default     = "latest"
}

variable "db_pool_size" {
  description = "SQLAlchemy QueuePool base size per EC2 node."
  type        = number
  default     = 8
}

variable "db_max_overflow" {
  description = "SQLAlchemy QueuePool max overflow per EC2 node."
  type        = number
  default     = 8
}

variable "enable_repository_worker" {
  description = "Whether to launch the lease-safe repository_sync worker container on EC2 nodes."
  type        = bool
  default     = true
}

variable "alb_deletion_protection" {
  description = "Enable ALB deletion protection."
  type        = bool
  default     = false
}

variable "ecr_force_delete" {
  description = "Allow deleting ECR repository even when images exist (convenient for capstone teardown)."
  type        = bool
  default     = true
}
