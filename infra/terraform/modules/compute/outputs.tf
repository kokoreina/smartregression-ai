output "ecr_repository_url" {
  description = "Amazon ECR repository URL for pushing backend Docker images."
  value       = aws_ecr_repository.backend.repository_url
}

output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer."
  value       = aws_lb.this.dns_name
}

output "alb_origin_domain" {
  description = "Origin hostname CloudFront connects to (alb.<domain> when custom domain enabled, else ALB DNS)."
  value       = var.enable_custom_domain ? aws_route53_record.alb_origin[0].fqdn : aws_lb.this.dns_name
}

output "alb_arn" {
  description = "ARN of the Application Load Balancer."
  value       = aws_lb.this.arn
}

output "asg_name" {
  description = "Name of the EC2 Auto Scaling Group."
  value       = aws_autoscaling_group.backend.name
}

output "cloudwatch_dashboard_name" {
  description = "Name of the CloudWatch Operations Dashboard."
  value       = aws_cloudwatch_dashboard.ops.dashboard_name
}
