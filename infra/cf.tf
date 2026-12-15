locals {
  account_id    = "10268f9d5bc93c824a03ccf8f7be6595"
  zone_id       = "b5d7abdb381edb723b0e0cb42fdd9145"
  lake_requests = "(http.host eq \"${module.lake.hostname}\")"
}

data "cloudflare_zone" "mallard_fish" {
  zone_id = local.zone_id
}

module "site" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-site"
  hostname     = data.cloudflare_zone.mallard_fish.name
}

module "lake" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-lake"
  hostname     = "lake.${data.cloudflare_zone.mallard_fish.name}"
}

module "console" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-console"
  hostname     = "console.${data.cloudflare_zone.mallard_fish.name}"
}

module "chart" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-chart"
  hostname     = "chart.${data.cloudflare_zone.mallard_fish.name}"
}

module "mcp" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-mcp"
  hostname     = "mcp.${data.cloudflare_zone.mallard_fish.name}"
}

module "notebook" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-notebook"
  hostname     = "notebook.${data.cloudflare_zone.mallard_fish.name}"
}

module "docs" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-docs"
  hostname     = "docs.${data.cloudflare_zone.mallard_fish.name}"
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
    expression  = "(http.host in {\"${module.console.hostname}\" \"${module.chart.hostname}\" \"${module.notebook.hostname}\" \"${module.docs.hostname}\"})"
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

# us-proxy.ts, run in Cloudflare's US East whatever the caller's region. `pnpm exec tsc -p infra`
# compiles it to us-proxy.js, which a plan reads.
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
