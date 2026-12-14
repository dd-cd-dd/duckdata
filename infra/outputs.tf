output "sites" {
  description = "Each site's URL, its Pages project (for `wrangler pages deploy --project-name`) and the project's pages.dev name."
  value = {
    for key, site in { site = module.site, lake = module.lake, console = module.console, chart = module.chart, mcp = module.mcp, notebook = module.notebook, docs = module.docs } :
    key => { url = site.url, project_name = site.project_name, subdomain = site.subdomain }
  }
}

output "us_proxy" {
  description = "The US proxy's base URL, token included: append <host>/<path> (`tofu output -raw us_proxy`)."
  value       = "https://${cloudflare_workers_custom_domain.us_proxy.hostname}/${random_password.us_proxy_token.result}/"
  sensitive   = true
}
