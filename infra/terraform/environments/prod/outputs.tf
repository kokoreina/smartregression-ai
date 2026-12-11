output "app_url" {
  description = "Primary public HTTPS URL of SmartRegression AI."
  value       = module.edge.app_url
}

output "cloudfront_distribution_id" {
  description = "CloudFront distribution ID for cache invalidation."
  value       = module.edge.cloudfront_distribution_id
}

output "cloudfront_domain_name" {
  description = "CloudFront default domain (*.cloudfront.net). Copy into frontend_origin_override when enable_custom_domain = false."
  value       = module.edge.cloudfront_domain_name
}

output "frontend_bucket_name" {
  description = "Private S3 bucket hosting frontend/dist/ via CloudFront OAC."
  value       = module.edge.frontend_bucket_name
}

output "waf_web_acl_arn" {
  description = "ARN of AWS WAFv2 Web ACL attached to CloudFront."
  value       = module.edge.waf_web_acl_arn
}

output "ecr_repository_url" {
  description = "Amazon ECR repository URL for pushing backend Docker images."
  value       = module.compute.ecr_repository_url
}

output "alb_dns_name" {
  description = "Application Load Balancer DNS name (protected by X-Origin-Verify & CloudFront prefix list)."
  value       = module.compute.alb_dns_name
}

output "asg_name" {
  description = "EC2 Auto Scaling Group name."
  value       = module.compute.asg_name
}

output "rds_endpoint" {
  description = "Multi-AZ Amazon RDS PostgreSQL 17 endpoint (private DB subnets only)."
  value       = module.database.db_endpoint
}

output "db_secret_arn" {
  description = "AWS Secrets Manager ARN for RDS master & runtime credentials."
  value       = module.security.db_secret_arn
}

output "app_secret_arn" {
  description = "AWS Secrets Manager ARN where operators store NVIDIA/Gemini, GitHub/Google OAuth, and Gmail SMTP keys."
  value       = module.security.app_secret_arn
}

output "kms_key_arn" {
  description = "Customer Managed AWS KMS Key ARN."
  value       = module.security.kms_key_arn
}

output "sns_alerts_topic_arn" {
  description = "Amazon SNS Topic ARN receiving CloudWatch and RDS alerts."
  value       = module.security.sns_alerts_topic_arn
}

output "cloudwatch_dashboard_name" {
  description = "CloudWatch Operations Dashboard name."
  value       = module.compute.cloudwatch_dashboard_name
}

output "nat_gateway_public_ips" {
  description = "Static outbound NAT Gateway Elastic IPs (for allowlisting if needed by external services)."
  value       = module.network.nat_gateway_public_ips
}
