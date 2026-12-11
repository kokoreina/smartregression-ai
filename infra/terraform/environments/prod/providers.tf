# Primary region: ap-southeast-1 (Singapore) matching the SmartRegression AI architecture diagram.
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "SmartRegression-AI"
      Team        = "C1SE.26"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

# Secondary alias: us-east-1 (N. Virginia) strictly required by AWS for CloudFront WAFv2 and CloudFront ACM certificates.
provider "aws" {
  alias  = "us_east_1"
  region = "us-east-1"

  default_tags {
    tags = {
      Project     = "SmartRegression-AI"
      Team        = "C1SE.26"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}
