locals {
  account_id    = "10268f9d5bc93c824a03ccf8f7be6595"
  zone_id       = "b5d7abdb381edb723b0e0cb42fdd9145"
  sites         = toset(["site", "lake", "console", "chart", "mcp", "notebook", "docs"])
  lake_requests = "(http.host eq \"${module.sites["lake"].hostname}\")"
}

data "cloudflare_zone" "mallard_fish" {
  zone_id = local.zone_id
}

module "sites" {
  source       = "./modules/pages_site"
  for_each     = local.sites
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-${each.key}"
  hostname     = each.key == "site" ? data.cloudflare_zone.mallard_fish.name : "${each.key}.${data.cloudflare_zone.mallard_fish.name}"
}

resource "cloudflare_ruleset" "mallard_fish_cache" {
  zone_id = local.zone_id
  name    = "default"
  kind    = "zone"
  phase   = "http_request_cache_settings"
  rules = [{
    description = "Cache the lake so Range requests get 206"
    expression  = local.lake_requests
    action      = "set_cache_settings"
    action_parameters = {
      cache       = true
      edge_ttl    = { mode = "respect_origin" }
      browser_ttl = { mode = "respect_origin" }
    }
    }, {
    description = "Keep Pages' Cache-Control on the console, the charts, the notebook and the docs"
    expression  = "(http.host in {${join(" ", [for key in ["console", "chart", "notebook", "docs"] : "\"${module.sites[key].hostname}\""])}})"
    action      = "set_cache_settings"
    action_parameters = {
      cache       = true
      edge_ttl    = { mode = "respect_origin" }
      browser_ttl = { mode = "respect_origin" }
    }
  }]
}

resource "cloudflare_ruleset" "mallard_fish_response_headers" {
  zone_id = local.zone_id
  name    = "default"
  kind    = "zone"
  phase   = "http_response_headers_transform"
  rules = [{
    description = "Let other origins read the lake"
    expression  = local.lake_requests
    action      = "rewrite"
    action_parameters = {
      headers = {
        "Access-Control-Allow-Origin"   = { operation = "set", value = "*" }
        "Access-Control-Expose-Headers" = { operation = "set", value = "Content-Range, Accept-Ranges" }
        "Cross-Origin-Resource-Policy"  = { operation = "set", value = "cross-origin" }
        "Timing-Allow-Origin"           = { operation = "set", value = "*" }
      }
    }
  }]
}

resource "random_password" "us_proxy_token" {
  length  = 32
  special = false
}

resource "cloudflare_workers_script" "us_proxy" {
  account_id         = local.account_id
  script_name        = "us-proxy"
  main_module        = "us-proxy.js"
  compatibility_date = "2026-10-01"
  content            = file("${path.module}/us-proxy.js")
  bindings           = [{ type = "secret_text", name = "TOKEN", text = random_password.us_proxy_token.result }]
  placement          = { mode = "targeted", target = [{ region = "aws:us-east-1" }] }
}

resource "cloudflare_workers_custom_domain" "us_proxy" {
  account_id = local.account_id
  zone_id    = local.zone_id
  hostname   = "us-proxy.${data.cloudflare_zone.mallard_fish.name}"
  service    = cloudflare_workers_script.us_proxy.script_name
}

# The duckdata sidebar's MCP server (mcp-sidebar.ts), at https://mcp.mallard.fish/sidebar: a zone
# route in front of the duckdata-mcp Pages site, whose other paths it leaves alone. Its two views,
# apps/mcp-sidebar's one-file pages (`pnpm exec vp run mcp-sidebar#build`), are uploaded beside it
# as text modules, which the script imports as ./sidebar.html and ./chart.html.
resource "cloudflare_workers_script" "mcp_sidebar" {
  account_id         = local.account_id
  script_name        = "mcp-sidebar"
  main_module        = "mcp-sidebar.js"
  compatibility_date = "2026-10-01"
  content            = file("${path.module}/mcp-sidebar.js")
  files = {
    "sidebar.html" = { content_file = "${path.module}/../apps/mcp-sidebar/dist/sidebar.html", content_type = "text/plain" }
    "chart.html"   = { content_file = "${path.module}/../apps/mcp-sidebar/dist/chart.html", content_type = "text/plain" }
  }
}

resource "cloudflare_workers_route" "mcp_sidebar" {
  zone_id = local.zone_id
  pattern = "${module.sites["mcp"].hostname}/sidebar*"
  script  = cloudflare_workers_script.mcp_sidebar.script_name
}

output "sites" {
  description = "Each site's URL, its Pages project (for `wrangler pages deploy --project-name`) and the project's pages.dev name."
  value       = { for key, site in module.sites : key => { url = site.url, project_name = site.project_name, subdomain = site.subdomain } }
}

output "mcp_sidebar" {
  description = "The duckdata sidebar's MCP connector URL."
  value       = "https://${module.sites["mcp"].hostname}/sidebar"
}

output "us_proxy" {
  description = "The US proxy's base URL, token included: append <host>/<path> (`tofu output -raw us_proxy`)."
  value       = "https://${cloudflare_workers_custom_domain.us_proxy.hostname}/${random_password.us_proxy_token.result}/"
  sensitive   = true
}
