terraform {
  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.30"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
    # Only in beta: tofu installs a pre-release only when the version is pinned exactly.
    neon = {
      source  = "neondatabase/neon"
      version = "0.19.0-beta.5"
    }
  }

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

provider "cloudflare" {}

provider "neon" {}
