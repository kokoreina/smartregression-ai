# AWS KMS Customer Managed Key (CMK), AWS Secrets Manager secrets, and Origin-Verify token.
# KMS encrypts RDS PostgreSQL, Secrets Manager, CloudWatch Logs, SNS Topic, S3 Frontend, and EC2 EBS.

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

resource "aws_kms_key" "main" {
  description             = "Customer Managed KMS Key for SmartRegression AI (${var.environment})"
  deletion_window_in_days = 14
  enable_key_rotation     = true

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "EnableAccountRootManagement"
        Effect = "Allow"
        Principal = {
          AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"
        }
        Action   = "kms:*"
        Resource = "*"
      },
      {
        Sid    = "AllowCloudWatchLogsUseOfKey"
        Effect = "Allow"
        Principal = {
          Service = "logs.${data.aws_region.current.name}.amazonaws.com"
        }
        Action = [
          "kms:Encrypt*",
          "kms:Decrypt*",
          "kms:ReEncrypt*",
          "kms:GenerateDataKey*",
          "kms:Describe*"
        ]
        Resource = "*"
        Condition = {
          ArnLike = {
            "kms:EncryptionContext:aws:logs:arn" = "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/${var.name_prefix}/*"
          }
        }
      },
      {
        Sid    = "AllowCloudWatchAndRDSToPublishToEncryptedSNS"
        Effect = "Allow"
        Principal = {
          Service = [
            "cloudwatch.amazonaws.com",
            "events.amazonaws.com",
            "rds.amazonaws.com"
          ]
        }
        Action = [
          "kms:GenerateDataKey*",
          "kms:Decrypt"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowCloudFrontOACToDecryptS3Objects"
        Effect = "Allow"
        Principal = {
          Service = "cloudfront.amazonaws.com"
        }
        Action = [
          "kms:Decrypt",
          "kms:Encrypt",
          "kms:GenerateDataKey*"
        ]
        Resource = "*"
        Condition = {
          StringEquals = {
            "AWS:SourceAccount" = data.aws_caller_identity.current.account_id
          }
        }
      },
      {
        Sid    = "AllowAutoScalingServiceLinkedRoleUseOfKey"
        Effect = "Allow"
        Principal = {
          AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling"
        }
        Action = [
          "kms:Encrypt",
          "kms:Decrypt",
          "kms:ReEncrypt*",
          "kms:GenerateDataKey*",
          "kms:DescribeKey"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowAutoScalingServiceLinkedRoleCreateGrant"
        Effect = "Allow"
        Principal = {
          AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling"
        }
        Action = [
          "kms:CreateGrant",
          "kms:ListGrants",
          "kms:RevokeGrant"
        ]
        Resource = "*"
        Condition = {
          Bool = {
            "kms:GrantIsForAWSResource" = "true"
          }
        }
      }
    ]
  })

  tags = {
    Name = "${var.name_prefix}-kms"
  }
}

resource "aws_kms_alias" "main" {
  name          = "alias/${var.name_prefix}"
  target_key_id = aws_kms_key.main.key_id
}

# --- Random strong secrets managed in AWS Secrets Manager (zero hardcoded credentials) ---
resource "random_password" "db_master" {
  length           = 28
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

resource "random_password" "db_runtime" {
  length           = 28
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

resource "random_password" "csrf_secret" {
  length  = 48
  special = false
}

resource "random_password" "origin_verify" {
  length  = 40
  special = false
}

# 1. Database master + least-privilege runtime credentials secret
resource "aws_secretsmanager_secret" "db" {
  name                    = "${var.name_prefix}/database"
  description             = "SmartRegression AI Multi-AZ RDS master and smartregression_web_runtime credentials"
  kms_key_id              = aws_kms_key.main.arn
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "db" {
  secret_id = aws_secretsmanager_secret.db.id
  secret_string = jsonencode({
    master_username  = var.db_master_username
    master_password  = random_password.db_master.result
    runtime_username = var.db_runtime_username
    runtime_password = random_password.db_runtime.result
    database_name    = var.db_name
  })
}

# 2. Application runtime secrets (CSRF, NVIDIA NIM / Gemini, GitHub/Google OAuth, Gmail SMTP)
# Operator updates placeholder values directly in AWS Secrets Manager console/CLI after apply.
resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.name_prefix}/application"
  description             = "SmartRegression AI runtime secrets (CSRF, OAuth, SMTP, NVIDIA NIM / Gemini)"
  kms_key_id              = aws_kms_key.main.arn
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string = jsonencode({
    SMARTREGRESSION_CSRF_SECRET                = random_password.csrf_secret.result
    SMARTREGRESSION_AI_PROVIDER                = "nvidia"
    SMARTREGRESSION_AI_MODEL                   = "nvidia/nemotron-3.5-lightning-30b-a3b"
    NVIDIA_API_KEY                             = ""
    GEMINI_API_KEY                             = ""
    SMARTREGRESSION_GITHUB_OAUTH_CLIENT_ID     = ""
    SMARTREGRESSION_GITHUB_OAUTH_CLIENT_SECRET = ""
    SMARTREGRESSION_GITHUB_WEBHOOK_SECRET      = ""
    SMARTREGRESSION_GOOGLE_OAUTH_CLIENT_ID     = ""
    SMARTREGRESSION_GOOGLE_OAUTH_CLIENT_SECRET = ""
    SMARTREGRESSION_SMTP_USERNAME              = ""
    SMARTREGRESSION_SMTP_PASSWORD              = ""
  })

  lifecycle {
    # Allow operators to populate real OAuth/SMTP/AI keys in Secrets Manager without Terraform reverting them
    ignore_changes = [secret_string]
  }
}

# 3. CloudFront -> ALB X-Origin-Verify secret header
resource "aws_secretsmanager_secret" "origin_verify" {
  name                    = "${var.name_prefix}/origin-verify"
  description             = "Shared secret header enforcing CloudFront-only access to the ALB"
  kms_key_id              = aws_kms_key.main.arn
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "origin_verify" {
  secret_id     = aws_secretsmanager_secret.origin_verify.id
  secret_string = jsonencode({ header_value = random_password.origin_verify.result })
}
