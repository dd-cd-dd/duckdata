output "pgconn_files" {
  description = "Each role's connection file, by role: absolute paths, for `uv run --env-file`."
  value       = { for key in keys(local.roles) : key => abspath("${local.dir}/${key}.env") }
}
