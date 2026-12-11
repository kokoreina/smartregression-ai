variable "project_name" {
  description = "Short project slug used in resource naming prefixes."
  type        = string
  default     = "smartregression"
}

variable "environment" {
  description = "Environment identifier (e.g. prod, staging)."
  type        = string
  default     = "prod"
}

variable "aws_region" {
  description = "Primary AWS region matching the architecture diagram."
  type        = string
  default     = "ap-southeast-1"
}

# --- Domain & Edge Toggles ---
variable "enable_custom_domain" {
  description = "Set true (default, full diagram parity) when Route 53 hosted zone & custom domain are ready; set false to deploy immediately on https://<dist>.cloudfront.net before buying a domain."
  type        = bool
  default     = true
}

variable "domain_name" {
  description = "Primary HTTPS application domain (e.g. app.smartregression.io). Required when enable_custom_domain = true."
  type        = string
  default     = ""
}

variable "route53_zone_id" {
  description = "Existing Route 53 Hosted Zone ID for domain_name. Required when enable_custom_domain = true."
  type        = string
  default     = ""
}

variable "frontend_origin_override" {
  description = "Optional HTTPS origin (e.g. https://d111111abcdef8.cloudfront.net) passed to SMARTREGRESSION_FRONTEND_ORIGIN when enable_custom_domain = false. Set this after first apply so __Host-* auth cookies and OAuth callbacks match your CloudFront URL."
  type        = string
  default     = ""
}

variable "cloudfront_price_class" {
  description = "CloudFront edge price class (PriceClass_200 includes Singapore / Asia-Pacific)."
  type        = string
  default     = "PriceClass_200"
}

variable "waf_rate_limit" {
  description = "WAFv2 rate limit per IP per 5-minute window."
  type        = number
  default     = 2000
}

# --- Network & Multi-AZ Cost Toggles ---
variable "vpc_cidr" {
  description = "VPC CIDR block."
  type        = string
  default     = "10.20.0.0/16"
}

variable "availability_zones" {
  description = "Two Availability Zones inside ap-southeast-1."
  type        = list(string)
  default     = ["ap-southeast-1a", "ap-southeast-1b"]
}

variable "public_subnet_cidrs" {
  description = "Public subnet CIDRs across AZ1a & AZ1b."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "private_app_subnet_cidrs" {
  description = "Private app subnet CIDRs across AZ1a & AZ1b."
  type        = list(string)
  default     = ["10.20.11.0/24", "10.20.12.0/24"]
}

variable "private_db_subnet_cidrs" {
  description = "Private database subnet CIDRs across AZ1a & AZ1b."
  type        = list(string)
  default     = ["10.20.21.0/24", "10.20.22.0/24"]
}

variable "single_nat_gateway" {
  description = "Set false (default) for 2x Multi-AZ NAT Gateways matching the architecture diagram; set true to save ~$32/month during test runs."
  type        = bool
  default     = false
}

# --- Compute (EC2 ASG + ALB + ECR) ---
variable "backend_port" {
  description = "FastAPI Uvicorn port."
  type        = number
  default     = 8000
}

variable "instance_type" {
  description = "EC2 backend instance type."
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
  description = "Maximum EC2 instances during CPU autoscaling."
  type        = number
  default     = 4
}

variable "backend_image_tag" {
  description = "Container image tag pulled from Amazon ECR."
  type        = string
  default     = "latest"
}

variable "enable_repository_worker" {
  description = "Run the background repository_sync worker container alongside FastAPI."
  type        = bool
  default     = true
}

variable "db_pool_size" {
  description = "SQLAlchemy QueuePool base pool size per EC2 node."
  type        = number
  default     = 8
}

variable "db_max_overflow" {
  description = "SQLAlchemy QueuePool max overflow per EC2 node."
  type        = number
  default     = 8
}

# --- Database (Multi-AZ Amazon RDS PostgreSQL 17) ---
variable "db_name" {
  description = "PostgreSQL database name."
  type        = string
  default     = "smartregression_product"
}

variable "db_master_username" {
  description = "RDS master migration username."
  type        = string
  default     = "sr_migration_admin"
}

variable "db_runtime_username" {
  description = "Least-privilege PostgreSQL runtime username."
  type        = string
  default     = "smartregression_web_runtime"
}

variable "db_engine_version" {
  description = "Amazon RDS PostgreSQL 17 version."
  type        = string
  default     = "17.12"
}

variable "db_instance_class" {
  description = "RDS instance class."
  type        = string
  default     = "db.t4g.micro"
}

variable "db_allocated_storage" {
  description = "Initial RDS gp3 storage (GiB)."
  type        = number
  default     = 20
}

variable "db_max_allocated_storage" {
  description = "Maximum autoscaled RDS gp3 storage (GiB)."
  type        = number
  default     = 60
}

variable "enable_multi_az_rds" {
  description = "Set true (default) for Multi-AZ Primary + Standby RDS matching the architecture diagram; set false to halve RDS cost during dev/staging tests."
  type        = bool
  default     = true
}

variable "db_backup_retention_days" {
  description = "Automated RDS backup retention in days."
  type        = number
  default     = 7
}

variable "db_deletion_protection" {
  description = "Enable RDS deletion protection (set false only for disposable capstone teardown)."
  type        = bool
  default     = false
}

variable "db_skip_final_snapshot" {
  description = "Skip final RDS snapshot on destroy (set true only for disposable capstone teardown)."
  type        = bool
  default     = true
}

# --- Observability & Alerts ---
variable "log_retention_days" {
  description = "CloudWatch Log Group retention in days."
  type        = number
  default     = 30
}

variable "alert_email" {
  description = "Operator email address subscribed to Amazon SNS alerts (leave empty to skip email subscription)."
  type        = string
  default     = ""
}

variable "alb_deletion_protection" {
  description = "Prevent accidental ALB deletion."
  type        = bool
  default     = false
}

variable "ecr_force_delete" {
  description = "Allow destroying ECR repository with images during teardown."
  type        = bool
  default     = true
}

variable "frontend_bucket_force_destroy" {
  description = "Allow destroying frontend S3 bucket with objects during teardown."
  type        = bool
  default     = true
}
