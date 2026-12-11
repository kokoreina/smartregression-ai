# Amazon ECR, Regional ACM Certificate (ap-southeast-1 -> ALB dashed arrow on diagram),
# Application Load Balancer enforcing X-Origin-Verify, EC2 Launch Template + Auto Scaling Group.

data "aws_region" "current" {}

data "aws_ssm_parameter" "al2023_ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# --- Amazon ECR Repository for SmartRegression Backend + Sync Worker image ---
resource "aws_ecr_repository" "backend" {
  name                 = "${var.name_prefix}-backend"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = var.ecr_force_delete

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = var.kms_key_arn
  }
}

resource "aws_ecr_lifecycle_policy" "backend" {
  repository = aws_ecr_repository.backend.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Retain last 10 tagged backend release images"
        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = 10
        }
        action = {
          type = "expire"
        }
      }
    ]
  })
}

# --- Regional ACM Certificate in ap-southeast-1 for CloudFront -> ALB HTTPS (dashed arrow on diagram) ---
locals {
  alb_origin_fqdn = var.enable_custom_domain ? "alb.${var.domain_name}" : ""
}

resource "aws_acm_certificate" "alb" {
  count             = var.enable_custom_domain ? 1 : 0
  domain_name       = local.alb_origin_fqdn
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name = "${var.name_prefix}-alb-acm"
  }
}

resource "aws_route53_record" "alb_cert_validation" {
  for_each = var.enable_custom_domain ? {
    for dvo in aws_acm_certificate.alb[0].domain_validation_options : dvo.domain_name => {
      name   = dvo.resource_record_name
      record = dvo.resource_record_value
      type   = dvo.resource_record_type
    }
  } : {}

  allow_overwrite = true
  name            = each.value.name
  records         = [each.value.record]
  ttl             = 60
  type            = each.value.type
  zone_id         = var.route53_zone_id
}

resource "aws_acm_certificate_validation" "alb" {
  count                   = var.enable_custom_domain ? 1 : 0
  certificate_arn         = aws_acm_certificate.alb[0].arn
  validation_record_fqdns = [for r in aws_route53_record.alb_cert_validation : r.fqdn]
}

# --- Application Load Balancer (Public Subnets across AZ1a & AZ1b) ---
resource "aws_lb" "this" {
  name                       = "${var.name_prefix}-alb"
  internal                   = false
  load_balancer_type         = "application"
  security_groups            = [var.alb_security_group_id]
  subnets                    = var.public_subnet_ids
  drop_invalid_header_fields = true
  idle_timeout               = 120
  enable_deletion_protection = var.alb_deletion_protection

  tags = {
    Name = "${var.name_prefix}-alb"
  }
}

resource "aws_route53_record" "alb_origin" {
  count   = var.enable_custom_domain ? 1 : 0
  zone_id = var.route53_zone_id
  name    = local.alb_origin_fqdn
  type    = "A"

  alias {
    name                   = aws_lb.this.dns_name
    zone_id                = aws_lb.this.zone_id
    evaluate_target_health = true
  }
}

resource "aws_lb_target_group" "backend" {
  name        = "${var.name_prefix}-backend-tg"
  port        = var.backend_port
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "instance"

  health_check {
    enabled             = true
    path                = "/health"
    protocol            = "HTTP"
    port                = tostring(var.backend_port)
    healthy_threshold   = 2
    unhealthy_threshold = 3
    interval            = 15
    timeout             = 5
    matcher             = "200"
  }

  deregistration_delay = 30
}

# HTTPS Listener (when custom domain + ACM ap-southeast-1 enabled) — default 403 unless X-Origin-Verify matches CloudFront
resource "aws_lb_listener" "https" {
  count             = var.enable_custom_domain ? 1 : 0
  load_balancer_arn = aws_lb.this.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = aws_acm_certificate_validation.alb[0].certificate_arn

  default_action {
    type = "fixed-response"

    fixed_response {
      content_type = "application/json"
      message_body = "{\"error\":\"direct_origin_access_forbidden\"}"
      status_code  = "403"
    }
  }
}

resource "aws_lb_listener_rule" "https_cloudfront_verified" {
  count        = var.enable_custom_domain ? 1 : 0
  listener_arn = aws_lb_listener.https[0].arn
  priority     = 10

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn
  }

  condition {
    http_header {
      http_header_name = "X-Origin-Verify"
      values           = [var.origin_verify_header_value]
    }
  }
}

# Fallback HTTP Listener ONLY when testing before purchasing a domain (enable_custom_domain = false)
# Still strictly locked to CloudFront prefix list SG + X-Origin-Verify secret header!
resource "aws_lb_listener" "http_no_domain" {
  count             = var.enable_custom_domain ? 0 : 1
  load_balancer_arn = aws_lb.this.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "fixed-response"

    fixed_response {
      content_type = "application/json"
      message_body = "{\"error\":\"direct_origin_access_forbidden\"}"
      status_code  = "403"
    }
  }
}

resource "aws_lb_listener_rule" "http_cloudfront_verified" {
  count        = var.enable_custom_domain ? 0 : 1
  listener_arn = aws_lb_listener.http_no_domain[0].arn
  priority     = 10

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn
  }

  condition {
    http_header {
      http_header_name = "X-Origin-Verify"
      values           = [var.origin_verify_header_value]
    }
  }
}

# --- EC2 Launch Template (Private Subnets AZ1a & AZ1b, IMDSv2 required, KMS-encrypted EBS) ---
resource "aws_launch_template" "backend" {
  name_prefix   = "${var.name_prefix}-backend-"
  image_id      = data.aws_ssm_parameter.al2023_ami.value
  instance_type = var.instance_type

  iam_instance_profile {
    name = var.ec2_instance_profile_name
  }

  vpc_security_group_ids = [var.ec2_security_group_id]

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required" # Enforce IMDSv2
    http_put_response_hop_limit = 1
  }

  monitoring {
    enabled = true
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      volume_size           = 20
      volume_type           = "gp3"
      encrypted             = true
      kms_key_id            = var.kms_key_arn
      delete_on_termination = true
    }
  }

  user_data = base64encode(templatefile("${path.module}/user_data.sh.tftpl", {
    aws_region               = data.aws_region.current.name
    ecr_repository_url       = aws_ecr_repository.backend.repository_url
    image_tag                = var.backend_image_tag
    db_secret_arn            = var.db_secret_arn
    app_secret_arn           = var.app_secret_arn
    rds_address              = var.rds_address
    rds_port                 = var.rds_port
    rds_db_name              = var.rds_db_name
    vpc_cidr                 = var.vpc_cidr
    backend_port             = var.backend_port
    frontend_origin          = var.frontend_origin
    backend_log_group        = var.backend_log_group_name
    worker_log_group         = var.worker_log_group_name
    db_pool_size             = var.db_pool_size
    db_max_overflow          = var.db_max_overflow
    enable_repository_worker = var.enable_repository_worker
  }))

  tag_specifications {
    resource_type = "instance"
    tags = {
      Name = "${var.name_prefix}-backend-ec2"
    }
  }

  lifecycle {
    create_before_destroy = true
  }
}

# --- EC2 Auto Scaling Group spanning AZ1a & AZ1b ---
resource "aws_autoscaling_group" "backend" {
  name                      = "${var.name_prefix}-asg"
  vpc_zone_identifier       = var.private_app_subnet_ids
  target_group_arns         = [aws_lb_target_group.backend.arn]
  min_size                  = var.asg_min_size
  desired_capacity          = var.asg_desired_capacity
  max_size                  = var.asg_max_size
  health_check_type         = "ELB"
  health_check_grace_period = 300
  wait_for_capacity_timeout = "0"

  launch_template {
    id      = aws_launch_template.backend.id
    version = "$Latest"
  }

  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 50
    }
  }

  tag {
    key                 = "Name"
    value               = "${var.name_prefix}-backend-ec2"
    propagate_at_launch = true
  }
}

resource "aws_autoscaling_policy" "cpu_target" {
  name                   = "${var.name_prefix}-cpu-target-70"
  autoscaling_group_name = aws_autoscaling_group.backend.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = 70.0
  }
}
