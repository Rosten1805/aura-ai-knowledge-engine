terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
    http = {
      source  = "hashicorp/http"
      version = "~> 3.4"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # bucket/region se pasan con -backend-config (ver backend.hcl.example);
  # así el nombre del bucket (con el account id) no queda hardcodeado ni
  # commiteado. use_lockfile sustituye a DynamoDB para el locking del
  # estado (ARCHITECTURE.md §2.4).
  backend "s3" {
    key          = "shared/terraform.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.aws_region
}
