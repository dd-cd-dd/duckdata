terraform {
  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.30"
    }
  }

  # The tfstate R2 bucket was created out-of-band. Authenticates from
  # AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY: the R2 S3 key pair of the
  # CLOUDFLARE_API_TOKEN token.
  backend "s3" {
    bucket       = "tfstate"
    key          = "duckdata/terraform.tfstate"
    region       = "auto"
    use_lockfile = true
    endpoints = {
      s3 = "https://10268f9d5bc93c824a03ccf8f7be6595.r2.cloudflarestorage.com"
    }
    use_path_style              = true
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_metadata_api_check     = true
    skip_s3_checksum            = true
  }
}

# Authenticates from the CLOUDFLARE_API_TOKEN environment variable.
provider "cloudflare" {}
