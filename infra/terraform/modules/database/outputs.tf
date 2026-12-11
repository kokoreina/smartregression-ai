output "db_instance_id" {
  description = "RDS DB instance identifier."
  value       = aws_db_instance.this.identifier
}

output "db_endpoint" {
  description = "RDS endpoint (host:port)."
  value       = aws_db_instance.this.endpoint
}

output "db_address" {
  description = "RDS hostname without port (used to build postgresql+psycopg DSNs)."
  value       = aws_db_instance.this.address
}

output "db_port" {
  description = "RDS PostgreSQL listening port."
  value       = aws_db_instance.this.port
}

output "db_name" {
  description = "RDS PostgreSQL database name."
  value       = aws_db_instance.this.db_name
}
