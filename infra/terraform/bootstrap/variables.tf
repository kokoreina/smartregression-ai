variable "aws_region" {
  description = "Primary AWS region for SmartRegression AI remote Terraform state."
  type        = string
  default     = "ap-southeast-1"
}

variable "state_bucket_name" {
  description = "Optional globally unique S3 bucket name for Terraform state; defaults to smartregression-tfstate-<account>-<region>."
  type        = string
  default     = ""
}
