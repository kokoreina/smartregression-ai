output "state_bucket_name" {
  description = "Encrypted S3 bucket storing Terraform remote state and native .tflock files."
  value       = aws_s3_bucket.tfstate.id
}

output "tfstate_kms_key_arn" {
  description = "KMS key ARN encrypting Terraform remote state."
  value       = aws_kms_key.tfstate.arn
}
