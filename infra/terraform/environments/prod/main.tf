# Root Production Composition — SmartRegression AI Multi-AZ AWS Architecture (ap-southeast-1)
# Wires 1-to-1 every service in the approved architecture diagram:
#   Route 53 -> WAFv2 + ACM + CloudFront
#     -> OAC -> Private S3 Frontend (KMS)
#     -> IGW -> ALB (X-Origin-Verify) -> EC2 Auto Scaling Group (AZ1a/AZ1b)
#       -> Multi-AZ Amazon RDS PostgreSQL 17 (Primary AZ1a + Standby AZ1b, force_ssl + KMS)
#       -> 2x NAT Gateways -> IGW -> External Services (GitHub, Gmail SMTP :587, NVIDIA NIM / Gemini, Google OAuth)
#       -> Secrets Manager + CloudWatch + Amazon SNS + AWS KMS

locals {
  name_prefix = "${var.project_name}-${var.environment}"

  resolved_frontend_origin = (
    var.enable_custom_domain
    ? "https://${var.domain_name}"
    : (var.frontend_origin_override != "" ? trimsuffix(var.frontend_origin_override, "/") : "https://pending-cloudfront-origin.invalid")
  )
}

check "custom_domain_inputs" {
  assert {
    condition     = !var.enable_custom_domain || (var.domain_name != "" && var.route53_zone_id != "")
    error_message = "When enable_custom_domain = true, both domain_name and route53_zone_id must be provided."
  }
}

module "network" {
  source = "../../modules/network"

  name_prefix              = local.name_prefix
  vpc_cidr                 = var.vpc_cidr
  availability_zones       = var.availability_zones
  public_subnet_cidrs      = var.public_subnet_cidrs
  private_app_subnet_cidrs = var.private_app_subnet_cidrs
  private_db_subnet_cidrs  = var.private_db_subnet_cidrs
  single_nat_gateway       = var.single_nat_gateway
  backend_port             = var.backend_port
  enable_custom_domain     = var.enable_custom_domain
}

module "security" {
  source = "../../modules/security"

  name_prefix         = local.name_prefix
  environment         = var.environment
  db_name             = var.db_name
  db_master_username  = var.db_master_username
  db_runtime_username = var.db_runtime_username
  log_retention_days  = var.log_retention_days
  alert_email         = var.alert_email
}

module "database" {
  source = "../../modules/database"

  name_prefix           = local.name_prefix
  private_db_subnet_ids = module.network.private_db_subnet_ids
  rds_security_group_id = module.network.rds_security_group_id
  kms_key_arn           = module.security.kms_key_arn
  sns_alerts_topic_arn  = module.security.sns_alerts_topic_arn
  db_name               = var.db_name
  db_master_username    = var.db_master_username
  db_master_password    = module.security.db_master_password
  engine_version        = var.db_engine_version
  instance_class        = var.db_instance_class
  allocated_storage     = var.db_allocated_storage
  max_allocated_storage = var.db_max_allocated_storage
  enable_multi_az_rds   = var.enable_multi_az_rds
  backup_retention_days = var.db_backup_retention_days
  deletion_protection   = var.db_deletion_protection
  skip_final_snapshot   = var.db_skip_final_snapshot
}

module "compute" {
  source = "../../modules/compute"

  name_prefix                = local.name_prefix
  vpc_id                     = module.network.vpc_id
  vpc_cidr                   = module.network.vpc_cidr
  public_subnet_ids          = module.network.public_subnet_ids
  private_app_subnet_ids     = module.network.private_app_subnet_ids
  alb_security_group_id      = module.network.alb_security_group_id
  ec2_security_group_id      = module.network.ec2_security_group_id
  ec2_instance_profile_name  = module.security.ec2_instance_profile_name
  kms_key_arn                = module.security.kms_key_arn
  db_secret_arn              = module.security.db_secret_arn
  app_secret_arn             = module.security.app_secret_arn
  origin_verify_header_value = module.security.origin_verify_header_value
  rds_instance_id            = module.database.db_instance_id
  rds_address                = module.database.db_address
  rds_port                   = module.database.db_port
  rds_db_name                = module.database.db_name
  backend_log_group_name     = module.security.backend_log_group_name
  worker_log_group_name      = module.security.worker_log_group_name
  sns_alerts_topic_arn       = module.security.sns_alerts_topic_arn
  enable_custom_domain       = var.enable_custom_domain
  domain_name                = var.domain_name
  route53_zone_id            = var.route53_zone_id
  frontend_origin            = local.resolved_frontend_origin
  backend_port               = var.backend_port
  instance_type              = var.instance_type
  asg_min_size               = var.asg_min_size
  asg_desired_capacity       = var.asg_desired_capacity
  asg_max_size               = var.asg_max_size
  backend_image_tag          = var.backend_image_tag
  db_pool_size               = var.db_pool_size
  db_max_overflow            = var.db_max_overflow
  enable_repository_worker   = var.enable_repository_worker
  alb_deletion_protection    = var.alb_deletion_protection
  ecr_force_delete           = var.ecr_force_delete
}

module "edge" {
  source = "../../modules/edge"

  providers = {
    aws           = aws
    aws.us_east_1 = aws.us_east_1
  }

  name_prefix                   = local.name_prefix
  kms_key_arn                   = module.security.kms_key_arn
  alb_origin_domain             = module.compute.alb_origin_domain
  origin_verify_header_value    = module.security.origin_verify_header_value
  enable_custom_domain          = var.enable_custom_domain
  domain_name                   = var.domain_name
  route53_zone_id               = var.route53_zone_id
  cloudfront_price_class        = var.cloudfront_price_class
  waf_rate_limit                = var.waf_rate_limit
  frontend_bucket_force_destroy = var.frontend_bucket_force_destroy
}
