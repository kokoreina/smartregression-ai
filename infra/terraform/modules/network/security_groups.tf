# Strict layered Security Groups enforcing the exact diagram traffic chain:
# CloudFront -> ALB (:443 or :80 if custom domain disabled) -> EC2 (:8000) -> RDS (:5432)
# EC2 Outbound -> NAT Gateway -> External Services (:443 HTTPS & :587 Gmail SMTP)

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "alb" {
  name        = "${var.name_prefix}-sg-alb"
  description = "ALB ingress restricted strictly to Amazon CloudFront origin-facing prefix list"
  vpc_id      = aws_vpc.this.id

  tags = {
    Name = "${var.name_prefix}-sg-alb"
  }
}

resource "aws_vpc_security_group_ingress_rule" "alb_https_from_cloudfront" {
  security_group_id = aws_security_group.alb.id
  description       = "Allow HTTPS 443 strictly from CloudFront origin-facing IPs"
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront.id
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_ingress_rule" "alb_http_from_cloudfront" {
  count             = var.enable_custom_domain ? 0 : 1
  security_group_id = aws_security_group.alb.id
  description       = "Fallback HTTP 80 from CloudFront only when testing without custom ACM domain"
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront.id
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "alb_to_ec2" {
  security_group_id            = aws_security_group.alb.id
  description                  = "Forward API requests and /health probes to EC2 FastAPI port 8000"
  referenced_security_group_id = aws_security_group.ec2.id
  from_port                    = var.backend_port
  to_port                      = var.backend_port
  ip_protocol                  = "tcp"
}

resource "aws_security_group" "ec2" {
  name        = "${var.name_prefix}-sg-ec2"
  description = "EC2 FastAPI & repository_sync nodes: ingress from ALB :8000 only, controlled egress"
  vpc_id      = aws_vpc.this.id

  tags = {
    Name = "${var.name_prefix}-sg-ec2"
  }
}

resource "aws_vpc_security_group_ingress_rule" "ec2_from_alb" {
  security_group_id            = aws_security_group.ec2.id
  description                  = "Allow FastAPI traffic strictly from ALB"
  referenced_security_group_id = aws_security_group.alb.id
  from_port                    = var.backend_port
  to_port                      = var.backend_port
  ip_protocol                  = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "ec2_to_rds" {
  security_group_id            = aws_security_group.ec2.id
  description                  = "Allow PostgreSQL TLS (5432) strictly to Multi-AZ RDS"
  referenced_security_group_id = aws_security_group.rds.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "ec2_https_egress" {
  security_group_id = aws_security_group.ec2.id
  description       = "Allow HTTPS 443 via NAT Gateway to GitHub, NVIDIA NIM, Google OAuth, ECR, SSM, Secrets Manager & CloudWatch"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "ec2_smtp_egress" {
  security_group_id = aws_security_group.ec2.id
  description       = "Allow STARTTLS SMTP 587 via NAT Gateway for GmailMailer account verification and password recovery"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 587
  to_port           = 587
  ip_protocol       = "tcp"
}

resource "aws_security_group" "rds" {
  name        = "${var.name_prefix}-sg-rds"
  description = "Multi-AZ RDS PostgreSQL 17: ingress strictly from EC2 backend SG on port 5432"
  vpc_id      = aws_vpc.this.id

  tags = {
    Name = "${var.name_prefix}-sg-rds"
  }
}

resource "aws_vpc_security_group_ingress_rule" "rds_from_ec2" {
  security_group_id            = aws_security_group.rds.id
  description                  = "Allow PostgreSQL 5432 strictly from EC2 Auto Scaling Group instances"
  referenced_security_group_id = aws_security_group.ec2.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}
