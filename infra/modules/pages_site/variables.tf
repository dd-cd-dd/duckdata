variable "account_id" {
  description = "The Cloudflare account that owns the Pages project."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-f]{32}$", var.account_id))
    error_message = "account_id must be a Cloudflare id: 32 lowercase hex characters."
  }
}

variable "zone_id" {
  description = "The Cloudflare zone that holds hostname: the CNAME is created in it."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-f]{32}$", var.zone_id))
    error_message = "zone_id must be a Cloudflare id: 32 lowercase hex characters."
  }
}

variable "project_name" {
  description = "The Pages project's name, unique in the account: what `wrangler pages deploy --project-name` takes."
  type        = string
  nullable    = false
}

variable "hostname" {
  description = "The name the site is served at: the zone's apex or a name under it, with no scheme and no trailing dot."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$", var.hostname))
    error_message = "hostname must be a bare lowercase DNS name, such as example.org or www.example.org."
  }
}
