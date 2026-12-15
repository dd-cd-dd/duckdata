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
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 4.7"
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

# The local Docker daemon: DOCKER_HOST if set, else the default socket.
provider "docker" {}

# Neon has two kinds of API key, and each is a provider here. The org key manages the duckdata
# organization's projects and what is in them; the personal key does what an org key cannot (API keys,
# regions, member roles). There is no default `neon` provider: every Neon resource names its key.
provider "neon" {
  alias   = "org"
  api_key = var.neon_org_api_key
}

provider "neon" {
  alias   = "personal"
  api_key = var.neon_personal_api_key
}

variable "neon_org_api_key" {
  description = "The duckdata organization's Neon API key: TF_VAR_neon_org_api_key in .env."
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "neon_personal_api_key" {
  description = "A Neon personal API key of a duckdata organization admin: TF_VAR_neon_personal_api_key in .env."
  type        = string
  sensitive   = true
  ephemeral   = true
}
