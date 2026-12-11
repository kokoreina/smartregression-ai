# Remote State Backend using S3 Native State Locking (Terraform >= 1.10, ZERO DynamoDB required).
# Initialize with:
#   terraform init -migrate-state `
#     -backend-config="bucket=smartregression-tfstate-506221082308-ap-southeast-1" `
#     -backend-config="key=prod/terraform.tfstate" `
#     -backend-config="region=ap-southeast-1" `
#     -backend-config="encrypt=true" `
#     -backend-config="use_lockfile=true"

terraform {
  backend "s3" {
    use_lockfile = true
  }
}
