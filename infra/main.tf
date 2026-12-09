data "cloudflare_zone" "mallard_fish" {
  zone_id = "b5d7abdb381edb723b0e0cb42fdd9145"
}

locals {
  notebook_host = "notebook.${data.cloudflare_zone.mallard_fish.name}"
  # The lake's files, as a rule expression: one definition, so the cache, CORS and preflight rules
  # below cannot drift apart.
  lake_files = "(http.host eq \"${data.cloudflare_zone.mallard_fish.name}\" and (starts_with(http.request.uri.path, \"/duckdata/\") or http.request.uri.path eq \"/catalog.duckdb\"))"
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

# The JupyterLite site, https://notebook.mallard.fish: a second direct-upload Pages project (so no
# source or build_config), filled by scripts/publish-notebooks.sh. Its own project and origin keep
# a notebook publish from ever touching the lake's deployment, and notebook code out of the lake's
# origin. The CNAME targets .subdomain because pages.dev names are global, so a project can be
# given a suffixed one.
resource "cloudflare_pages_project" "notebook" {
  account_id        = cloudflare_pages_project.duckdata.account_id
  name              = "duckdata-notebook"
  production_branch = "main"
}

# After its CNAME: the order the apex pair happened to get (DNS 0.46 s before the domain), which
# verified. Nothing else orders the two, and the provider does not wait for a domain to verify:
# this one read `error` ("Domain is incorrectly configured") for a minute after the apply, then
# `pending` while its certificate was issued, and `active` within 5 minutes.
resource "cloudflare_pages_domain" "notebook_mallard_fish" {
  account_id   = cloudflare_pages_project.notebook.account_id
  project_name = cloudflare_pages_project.notebook.name
  name         = local.notebook_host
  depends_on   = [cloudflare_dns_record.notebook_mallard_fish_pages]
}

resource "cloudflare_dns_record" "notebook_mallard_fish_pages" {
  zone_id = data.cloudflare_zone.mallard_fish.id
  name    = local.notebook_host
  type    = "CNAME"
  content = cloudflare_pages_project.notebook.subdomain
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
    expression  = local.lake_files
    action      = "set_cache_settings"
    action_parameters = {
      cache       = true
      edge_ttl    = { mode = "respect_origin" }
      browser_ttl = { mode = "respect_origin" }
    }
    }, {
    # A zone has one ruleset per phase, so the notebook site's rule lives here. The zone's Browser
    # Cache TTL (14400 s) replaces Pages' `max-age=0, must-revalidate` on every file Cloudflare
    # caches by default (.js, .css, fonts, images), and JupyterLite loads scripts by unhashed name
    # (config-utils.js, bootstrap.js), so a returning browser would run 4-hour-old code after a
    # republish. Measured on this account's other Pages domain, same setting: favicon.ico came back
    # `max-age=14400` where Pages had sent `max-age=0`. respect_origin keeps Pages' header.
    description = "Keep Pages' Cache-Control on the notebook site"
    expression  = "(http.host eq \"${local.notebook_host}\")"
    action      = "set_cache_settings"
    action_parameters = {
      cache       = true
      edge_ttl    = { mode = "respect_origin" }
      browser_ttl = { mode = "respect_origin" }
    }
  }]
}

# CORS for the lake, so a page on another origin (notebook.mallard.fish) can read it. Pages already
# sends Access-Control-Allow-Origin: * on these files; this states it instead of leaning on a
# default, and adds what the default lacks: scripts may read Content-Range and Accept-Ranges, and a
# page under COEP require-corp may load the files in no-cors mode (Cross-Origin-Resource-Policy;
# CORS reads work under COEP without it, measured). `*` rather than the notebook origin: the lake
# is public, read-only and takes no credentials, and a static header cannot echo Origin, so no Vary
# is needed either.
# NEVER add ETag to the exposed headers. duckdb-wasm's httpfs sends If-Match as soon as it can read
# an ETag, and through its encodeURI bug (duckdb-wasm#2306) a malformed one, `%22<etag>%22`; that
# header needs a preflight, so every cross-origin reader that works today would then depend on the
# preflight Worker below, and without it ATTACH fails with a misleading `HTTP 404 Not Found`.
resource "cloudflare_ruleset" "mallard_fish_response_headers" {
  zone_id = data.cloudflare_zone.mallard_fish.id
  name    = "default"
  kind    = "zone"
  phase   = "http_response_headers_transform"
  rules = [{
    description = "Let other origins read the lake files"
    expression  = local.lake_files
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

# Pages answers every OPTIONS with 405, so a cross-origin read that a browser preflights fails:
# a suffix range (bytes=-N) or If-None-Match in any browser, and every call from Python `requests`
# in Firefox, which preflights its script-set User-Agent (Chromium does not). On the Free plan only
# a Worker can answer 204, and a Workers route cannot match on method, so a route on the lake paths
# would spend the 100k Worker requests a day on the reads themselves (an attach alone is ~24). So
# this rule moves only the OPTIONS requests to one path, and only that path is routed to the Worker:
# GET and HEAD never reach it. Cloudflare's docs do not say whether a Workers route is matched
# before or after a URL rewrite; measured here, it is after: OPTIONS /catalog.duckdb gets the
# Worker's 204. The response-header rule above no longer matches a rewritten preflight, so the
# Worker sets its own CORS headers.
resource "cloudflare_ruleset" "mallard_fish_preflight" {
  zone_id = data.cloudflare_zone.mallard_fish.id
  name    = "default"
  kind    = "zone"
  phase   = "http_request_transform"
  rules = [{
    description = "Send the lake's CORS preflights to the Worker that answers them"
    expression  = "(http.request.method eq \"OPTIONS\" and ${local.lake_files})"
    action      = "rewrite"
    action_parameters = {
      uri = { path = { value = "/cors-preflight" } }
    }
  }]
}

resource "cloudflare_workers_script" "lake_cors_preflight" {
  account_id         = cloudflare_pages_project.duckdata.account_id
  script_name        = "lake-cors-preflight"
  main_module        = "cors-preflight.js"
  compatibility_date = "2026-10-01"
  content            = file("${path.module}/cors-preflight.js")
}

# The trailing * is for query strings: a route matches the whole URL and a pattern cannot hold a
# query, and the rewrite above keeps the request's (catalog.duckdb?v=1 -> /cors-preflight?v=1).
resource "cloudflare_workers_route" "lake_cors_preflight" {
  zone_id = data.cloudflare_zone.mallard_fish.id
  pattern = "${data.cloudflare_zone.mallard_fish.name}/cors-preflight*"
  script  = cloudflare_workers_script.lake_cors_preflight.script_name
}
