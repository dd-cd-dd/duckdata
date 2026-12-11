output "project_name" {
  description = "The Pages project's name, for `wrangler pages deploy --project-name`."
  value       = cloudflare_pages_project.this.name
}

output "hostname" {
  description = "The name the site is served at, as given: usable before the custom domain is attached."
  value       = var.hostname
}

output "subdomain" {
  description = "The project's pages.dev name, which the CNAME targets. No zone rule applies there."
  value       = cloudflare_pages_project.this.subdomain
}

output "url" {
  description = "Where the site is served."
  value       = "https://${var.hostname}/"
}
