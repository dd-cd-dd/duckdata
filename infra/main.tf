data "cloudflare_zone" "mallard_fish" {
  zone_id = "b5d7abdb381edb723b0e0cb42fdd9145"
}

resource "cloudflare_pages_project" "duckdata" {
  account_id        = "10268f9d5bc93c824a03ccf8f7be6595"
  name              = "duckdata"
  production_branch = "main"
}

resource "cloudflare_pages_domain" "mallard_fish" {
  account_id   = cloudflare_pages_project.duckdata.account_id
  project_name = cloudflare_pages_project.duckdata.name
  name         = data.cloudflare_zone.mallard_fish.name
}

resource "cloudflare_dns_record" "mallard_fish_pages" {
  zone_id = data.cloudflare_zone.mallard_fish.id
  name    = data.cloudflare_zone.mallard_fish.name
  type    = "CNAME"
  content = cloudflare_pages_project.duckdata.subdomain
  ttl     = 1
  proxied = true
}

# Cloudflare serves HTTP Range only from the zone cache, and .parquet/.duckdb are not cacheable by
# default, so without this rule Pages answers every ranged GET with the whole file and its HEAD
# with no Content-Length, and DuckDB downloads every file whole. Respecting the origin TTLs keeps
# _headers in charge: the data files stay immutable for a year, and catalog.duckdb (no-cache) is
# revalidated against Pages on every request, so a publish is visible at once with no purge.
resource "cloudflare_ruleset" "mallard_fish_cache" {
  zone_id = data.cloudflare_zone.mallard_fish.id
  name    = "default"
  kind    = "zone"
  phase   = "http_request_cache_settings"
  rules = [{
    description = "Cache the lake files so Range requests get 206"
    expression  = "(http.host eq \"${data.cloudflare_zone.mallard_fish.name}\" and (starts_with(http.request.uri.path, \"/duckdata/\") or http.request.uri.path eq \"/catalog.duckdb\"))"
    action      = "set_cache_settings"
    action_parameters = {
      cache       = true
      edge_ttl    = { mode = "respect_origin" }
      browser_ttl = { mode = "respect_origin" }
    }
  }]
}
