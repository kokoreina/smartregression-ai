variable "name_prefix" {
  description = "Resource naming prefix (e.g. smartregression-prod)."
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "availability_zones" {
  description = "Two Availability Zones inside ap-southeast-1."
  type        = list(string)
  default     = ["ap-southeast-1a", "ap-southeast-1b"]

  validation {
    condition     = length(var.availability_zones) == 2
    error_message = "Exactly 2 Availability Zones are required to match the Multi-AZ architecture."
  }
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for the two Public Subnets (ALB & NAT Gateways)."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "private_app_subnet_cidrs" {
  description = "CIDR blocks for the two Backend Private Subnets (EC2 ASG)."
  type        = list(string)
  default     = ["10.20.11.0/24", "10.20.12.0/24"]
}

variable "private_db_subnet_cidrs" {
  description = "CIDR blocks for the two Database Private Subnets (Primary & Standby RDS)."
  type        = list(string)
  default     = ["10.20.21.0/24", "10.20.22.0/24"]
}

variable "single_nat_gateway" {
  description = "Set false (default) for 2x Multi-AZ NAT Gateways matching the diagram; set true to reduce cost during dev tests."
  type        = bool
  default     = false
}

variable "backend_port" {
  description = "Container/Uvicorn port on EC2 instances."
  type        = number
  default     = 8000
}

variable "enable_custom_domain" {
  description = "Whether custom Route 53 + ACM HTTPS is active on ALB."
  type        = bool
  default     = true
}
