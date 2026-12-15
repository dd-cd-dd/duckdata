variable "backend" {
  description = "Where the Postgres server runs: neon, duckdata's Neon project, or docker, the repo's compose.yaml."
  type        = string
  nullable    = false

  validation {
    condition     = contains(["neon", "docker"], var.backend)
    error_message = "backend must be neon or docker."
  }
}

variable "pgconn_file_location" {
  description = "The directory each role's <role>.env is written to: absolute, or relative to the root module's directory."
  type        = string
  nullable    = false
}
