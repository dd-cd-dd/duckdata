variable "backend" {
  description = "Where the Postgres server runs: neon, duckdata's Neon project."
  type        = string
  nullable    = false

  validation {
    condition     = contains(["neon"], var.backend)
    error_message = "backend must be neon."
  }
}

variable "pgconn_file_location" {
  description = "The directory each role's <role>.env is written to: absolute, or relative to the root module's directory."
  type        = string
  nullable    = false
}
