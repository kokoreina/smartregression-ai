# Multi-AZ Amazon RDS PostgreSQL 17 (Primary AZ1a <-> Synchronous Standby AZ1b)
# Private DB Subnets only, KMS-encrypted storage, forced TLS (rds.force_ssl = 1),
# automated backups, and SNS failover event subscription.

resource "aws_db_subnet_group" "this" {
  name        = "${var.name_prefix}-db-subnets"
  description = "Private DB subnets across AZ1a and AZ1b for SmartRegression AI RDS PostgreSQL 17"
  subnet_ids  = var.private_db_subnet_ids

  tags = {
    Name = "${var.name_prefix}-db-subnets"
  }
}

resource "aws_db_parameter_group" "postgres17" {
  name        = "${var.name_prefix}-pg17-params"
  family      = "postgres17"
  description = "Enforce TLS and safe query logging on SmartRegression AI PostgreSQL 17"

  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }

  parameter {
    name  = "log_min_duration_statement"
    value = "1000"
  }

  parameter {
    name  = "log_connections"
    value = "1"
  }
}

resource "aws_db_instance" "this" {
  identifier                      = "${var.name_prefix}-postgres"
  engine                          = "postgres"
  engine_version                  = var.engine_version
  instance_class                  = var.instance_class
  allocated_storage               = var.allocated_storage
  max_allocated_storage           = var.max_allocated_storage
  storage_type                    = "gp3"
  storage_encrypted               = true
  kms_key_id                      = var.kms_key_arn
  db_name                         = var.db_name
  username                        = var.db_master_username
  password                        = var.db_master_password
  port                            = 5432
  multi_az                        = var.enable_multi_az_rds
  publicly_accessible             = false
  db_subnet_group_name            = aws_db_subnet_group.this.name
  vpc_security_group_ids          = [var.rds_security_group_id]
  parameter_group_name            = aws_db_parameter_group.postgres17.name
  backup_retention_period         = var.backup_retention_days
  backup_window                   = "18:00-19:00"
  maintenance_window              = "sun:19:30-sun:20:30"
  copy_tags_to_snapshot           = true
  auto_minor_version_upgrade      = true
  deletion_protection             = var.deletion_protection
  skip_final_snapshot             = var.skip_final_snapshot
  final_snapshot_identifier       = var.skip_final_snapshot ? null : "${var.name_prefix}-final-snapshot"
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]

  tags = {
    Name = "${var.name_prefix}-postgres"
  }
}

# Publish RDS failover, failure, and availability events directly to Amazon SNS
resource "aws_db_event_subscription" "rds_alerts" {
  name      = "${var.name_prefix}-rds-events"
  sns_topic = var.sns_alerts_topic_arn

  source_type = "db-instance"
  source_ids  = [aws_db_instance.this.identifier]

  event_categories = [
    "failover",
    "failure",
    "low storage",
    "availability",
    "recovery"
  ]
}
