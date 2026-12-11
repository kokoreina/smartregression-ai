variable "name_prefix" {
  description = "Resource naming prefix (e.g. smartregression-prod)."
  type        = string
}

variable "kms_key_arn" {
  description = "Customer Managed KMS Key ARN encrypting the S3 frontend bucket."
  type        = string
}

variable "alb_origin_domain" {
  description = "Origin domain name for ALB (alb.<domain> when custom domain enabled, else ALB DNS)."
  type        = string
}

variable "origin_verify_header_value" {
  description = "Shared X-Origin-Verify secret header injected by CloudFront toward ALB."
  type        = string
  sensitive   = true
}

variable "enable_custom_domain" {
  description = "True to provision ACM (us-east-1) + Route 53 A/AAAA ALIAS records for custom domain."
  type        = bool
  default     = true
}

variable "domain_name" {
  description = "Primary HTTPS application domain (e.g. app.smartregression.io)."
  type        = string
  default     = ""
}

variable "route53_zone_id" {
  description = "Route 53 Hosted Zone ID for DNS records and ACM validation."
  type        = string
  default     = ""
}

variable "cloudfront_price_class" {
  description = "CloudFront price class (PriceClass_200 includes Singapore / Asia-Pacific edge POPs)."
  type        = string
  default     = "PriceClass_200"
}

variable "waf_rate_limit" {
  description = "Maximum requests per 5-minute window per client IP enforced by AWS WAFv2."
  type        = number
  default     = 2000
}

variable "frontend_bucket_force_destroy" {
  description = "Allow deleting frontend S3 bucket during teardown even if objects exist."
  type        = bool
  default     = true
}
