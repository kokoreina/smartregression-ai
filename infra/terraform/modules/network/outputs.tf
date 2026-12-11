output "vpc_id" {
  description = "ID of the SmartRegression AI VPC."
  value       = aws_vpc.this.id
}

output "vpc_cidr" {
  description = "CIDR block of the VPC (used by uvicorn --forwarded-allow-ips)."
  value       = aws_vpc.this.cidr_block
}

output "internet_gateway_id" {
  description = "ID of the Internet Gateway."
  value       = aws_internet_gateway.this.id
}

output "public_subnet_ids" {
  description = "Public subnet IDs (AZ1a, AZ1b) hosting ALB and NAT Gateways."
  value       = aws_subnet.public[*].id
}

output "private_app_subnet_ids" {
  description = "Private app subnet IDs (AZ1a, AZ1b) hosting EC2 Auto Scaling instances."
  value       = aws_subnet.private_app[*].id
}

output "private_db_subnet_ids" {
  description = "Private DB subnet IDs (AZ1a, AZ1b) hosting Multi-AZ RDS PostgreSQL 17."
  value       = aws_subnet.private_db[*].id
}

output "nat_gateway_public_ips" {
  description = "Static Elastic IPs of the outbound NAT Gateways."
  value       = aws_eip.nat[*].public_ip
}

output "alb_security_group_id" {
  description = "Security Group ID for the Application Load Balancer."
  value       = aws_security_group.alb.id
}

output "ec2_security_group_id" {
  description = "Security Group ID for the EC2 backend Auto Scaling Group."
  value       = aws_security_group.ec2.id
}

output "rds_security_group_id" {
  description = "Security Group ID for the Multi-AZ Amazon RDS PostgreSQL 17 instance."
  value       = aws_security_group.rds.id
}
