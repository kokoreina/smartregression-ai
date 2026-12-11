output "frontend_bucket_name" {
  description = "Private S3 bucket name storing the built React/Vite frontend assets."
  value       = aws_s3_bucket.frontend.id
}

output "frontend_bucket_arn" {
  description = "ARN of the private S3 frontend bucket."
  value       = aws_s3_bucket.frontend.arn
}

output "cloudfront_distribution_id" {
  description = "Amazon CloudFront distribution ID (used for cache invalidations)."
  value       = aws_cloudfront_distribution.this.id
}

output "cloudfront_domain_name" {
  description = "Default CloudFront domain name (*.cloudfront.net)."
  value       = aws_cloudfront_distribution.this.domain_name
}

output "waf_web_acl_arn" {
  description = "ARN of the AWS WAFv2 Web ACL protecting CloudFront."
  value       = aws_wafv2_web_acl.cloudfront.arn
}

output "app_url" {
  description = "Primary public HTTPS URL of SmartRegression AI."
  value       = var.enable_custom_domain ? "https://${var.domain_name}" : "https://${aws_cloudfront_distribution.this.domain_name}"
}
