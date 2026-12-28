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
    neon = {
      source  = "neondatabase/neon"
      version = "0.19.0-beta.5"
    }
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 4.7"
    }
    github = {
      source  = "integrations/github"
      version = "~> 6.13"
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

provider "docker" {}

# The token is a variable, not GITHUB_TOKEN: with none, the provider falls back to `gh auth token`,
# whoever that is. It does the same with an empty one, which the variable refuses.
provider "github" {
  owner = "dd-cd-dd"
  token = var.github_token
}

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

variable "github_token" {
  description = "A fine-grained GitHub token of dd-cd-dd for the duckdata repository, with Administration and Environments read and write: TF_VAR_github_token in .env."
  type        = string
  sensitive   = true
  ephemeral   = true

  validation {
    condition     = var.github_token != ""
    error_message = "TF_VAR_github_token is empty: see infra/README.md."
  }
}
