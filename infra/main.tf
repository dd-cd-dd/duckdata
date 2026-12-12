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

resource "cloudflare_ruleset" "mallard_fish_preflight" {
  zone_id = local.zone_id
  name    = "default"
  kind    = "zone"
  phase   = "http_request_transform"
  rules = [{
    description = "Send the lake's CORS preflights to the Worker that answers them"
    expression  = "(http.request.method eq \"OPTIONS\" and ${local.lake_requests})"
    action      = "rewrite"
    action_parameters = {
      uri = { path = { value = "/cors-preflight" } }
    }
  }]
}

resource "cloudflare_workers_script" "lake_cors_preflight" {
  account_id         = local.account_id
  script_name        = "lake-cors-preflight"
  main_module        = "cors-preflight.js"
  compatibility_date = "2026-10-01"
  content            = file("${path.module}/cors-preflight.js")
}

resource "cloudflare_workers_route" "lake_cors_preflight" {
  zone_id = local.zone_id
  pattern = "${module.lake.hostname}/cors-preflight*"
  script  = cloudflare_workers_script.lake_cors_preflight.script_name
}

# us-proxy.ts, run in Cloudflare's US East whatever the caller's region. `just us-proxy` compiles
# it to us-proxy.js, which a plan reads.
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
