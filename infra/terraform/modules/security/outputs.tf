output "kms_key_arn" {
  description = "ARN of the project KMS Customer Managed Key."
  value       = aws_kms_key.main.arn
}

output "kms_key_id" {
  description = "ID of the project KMS Customer Managed Key."
  value       = aws_kms_key.main.id
}

output "db_secret_arn" {
  description = "ARN of the Secrets Manager database credentials secret."
  value       = aws_secretsmanager_secret.db.arn
}

output "app_secret_arn" {
  description = "ARN of the Secrets Manager application runtime secret."
  value       = aws_secretsmanager_secret.app.arn
}

output "db_master_password" {
  description = "Generated master password for initial RDS provisioning (sensitive)."
  value       = random_password.db_master.result
  sensitive   = true
}

output "origin_verify_header_value" {
  description = "Shared X-Origin-Verify secret enforced between CloudFront and ALB (sensitive)."
  value       = random_password.origin_verify.result
  sensitive   = true
}

output "ec2_instance_profile_name" {
  description = "IAM Instance Profile name attached to EC2 Auto Scaling instances."
  value       = aws_iam_instance_profile.ec2.name
}

output "ec2_iam_role_arn" {
  description = "IAM Role ARN for EC2 Auto Scaling instances."
  value       = aws_iam_role.ec2.arn
}

output "backend_log_group_name" {
  description = "CloudWatch Log Group name for FastAPI backend containers."
  value       = aws_cloudwatch_log_group.backend.name
}

output "worker_log_group_name" {
  description = "CloudWatch Log Group name for repository_sync worker containers."
  value       = aws_cloudwatch_log_group.worker.name
}

output "system_log_group_name" {
  description = "CloudWatch Log Group name for EC2 bootstrap/system logs."
  value       = aws_cloudwatch_log_group.system.name
}

output "sns_alerts_topic_arn" {
  description = "ARN of the KMS-encrypted Amazon SNS alerts topic."
  value       = aws_sns_topic.alerts.arn
}
