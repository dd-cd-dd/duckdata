locals {
  account_id = "10268f9d5bc93c824a03ccf8f7be6595"
  zone_id    = "b5d7abdb381edb723b0e0cb42fdd9145"
  # Every request for the lake, as a rule expression: one definition, so the cache, CORS and
  # preflight rules below cannot drift apart. The host alone, where it used to name /duckdata/ and
  # /catalog.duckdb: those paths only told the lake from the console when both shared the apex, and
  # this host serves nothing but the lake, so anything the lake gains is covered with no rule to
  # edit. What the host adds over the paths is the missing files outside /duckdata/, and each rule
  # is right for them: Pages sends a 404 with `no-store`, so it is never cached (measured under
  # the path rule: cf-cache-status BYPASS); CORS headers on a 404 let a cross-origin reader see the
  # status instead of a network error; and a preflight says nothing about whether its path exists.
  lake_requests = "(http.host eq \"${module.lake.hostname}\")"
}

data "cloudflare_zone" "mallard_fish" {
  zone_id = local.zone_id
}

# Five direct-upload Pages projects, one per host, each filled by its own scripts/publish-*.sh. A
# Pages deployment is a project's full manifest, so separate projects keep a publish of one site
# from ever restaging or replacing another; separate origins keep the notebook's code, which is
# whatever a visitor runs, off the origins of the lake, the console and the landing page.
# Every deploy directory carries a 404.html: without one Pages answers a missing path with
# index.html and a 200.

# The landing page that explains the project: site/, by scripts/publish-site.sh.
module "site" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-site"
  hostname     = data.cloudflare_zone.mallard_fish.name
}

# The lake, attached as ducklake:https://lake.mallard.fish/catalog.duckdb: lake-site/ (the catalog
# and the parquet files under duckdata/), by scripts/publish-lake.sh. Read it at this host and never
# at the project's pages.dev name: every rule below is a zone rule and pages.dev is outside the
# zone, so there a ranged GET gets the whole file (measured: 200 and all 12.6 MB of the catalog for
# bytes=0-99) and DuckDB fails with `Server sent back more data than expected`.
module "lake" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-lake"
  hostname     = "lake.${data.cloudflare_zone.mallard_fish.name}"
}

# The lake console, which reads the lake cross-origin: apps/dd-console/dist/, by
# scripts/publish-console.sh.
module "console" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-console"
  hostname     = "console.${data.cloudflare_zone.mallard_fish.name}"
}

# The dashboards, which read the lake cross-origin like the console: apps/dd-chart/dist/, by
# scripts/publish-chart.sh.
module "chart" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-chart"
  hostname     = "chart.${data.cloudflare_zone.mallard_fish.name}"
}

# The JupyterLite site: notebook-site/, by scripts/publish-notebooks.sh.
module "notebook" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-notebook"
  hostname     = "notebook.${data.cloudflare_zone.mallard_fish.name}"
}

# The docs site, docs/ rendered by Astro with docs/README.md as its index: apps/dd-docs/dist/, by
# scripts/publish-docs.sh.
module "docs" {
  source       = "./modules/pages_site"
  account_id   = local.account_id
  zone_id      = local.zone_id
  project_name = "duckdata-docs"
  hostname     = "docs.${data.cloudflare_zone.mallard_fish.name}"
}

# A zone has one ruleset per phase, so each ruleset below holds every rule of its phase, whichever
# site the rule is for.
resource "cloudflare_ruleset" "mallard_fish_cache" {
  zone_id = local.zone_id
  name    = "default"
  kind    = "zone"
  phase   = "http_request_cache_settings"
  rules = [{
    # Cloudflare serves HTTP Range only from the zone cache, and .parquet/.duckdb are not cacheable
    # by default, so without this rule Pages answers every ranged GET with the whole file and its
    # HEAD with no Content-Length, and DuckDB downloads every file whole. Respecting the origin
    # TTLs keeps lake-site/_headers in charge: the data files stay immutable for a year, and
    # catalog.duckdb (no-cache) is revalidated against Pages on every request, so a publish is
    # visible at once with no purge.
    description = "Cache the lake so Range requests get 206"
    expression  = local.lake_requests
    action      = "set_cache_settings"
    action_parameters = {
      cache       = true
      edge_ttl    = { mode = "respect_origin" }
      browser_ttl = { mode = "respect_origin" }
    }
    }, {
    # The zone's Browser Cache TTL (14400 s) replaces Pages' `max-age=0, must-revalidate` on every
    # file Cloudflare caches by default (.js, .css, .svg, fonts, images), so a returning browser
    # would use a 4-hour-old copy of any such file whose name does not change when its content
    # does. Measured on this account's other Pages domain, same setting: favicon.ico came back
    # `max-age=14400` where Pages had sent `max-age=0`. respect_origin keeps Pages' header.
    # The notebook needs it: JupyterLite loads scripts by unhashed name (config-utils.js,
    # bootstrap.js), so it would run old code after a republish. So do the docs: Astro hashes its
    # own assets, but Pagefind's search loads pagefind.js and pagefind-entry.json by plain name,
    # and a stale entry file names index chunks the new deployment no longer has. The console
    # needs it least, Vite hashing every asset name, and is listed so that a file added under a
    # plain name (a favicon) does not go stale.
    # The landing page is left out. It is HTML only (styles and icon inline, and its CSP allows
    # nothing else), and HTML is not cached by default, so it has nothing to keep fresh. Listing it
    # would also make every path on the apex cache-eligible again, and the apex is where the lake
    # was first served: its parquet was cached there as immutable for a year (measured before the
    # move: HIT at age 193127), and a .parquet no cache rule matches is not served from the cache
    # (measured on the same host: /catalog.duckdb.wal, outside the old rule, was DYNAMIC). A file
    # the landing page later links by a plain name is the reason to add the host here, with a
    # purge of the apex.
    # Its action is the lake rule's, but it is its own rule: this one is about freshness and the
    # lake's about Range, and neither should change with the other.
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

# CORS for the lake, so a page on another origin (the console, the notebook) can read it. Pages
# already sends Access-Control-Allow-Origin: * on its files; this states it instead of leaning on a
# default, and adds what the default lacks: scripts may read Content-Range and Accept-Ranges, and a
# page under COEP require-corp may load the files in no-cors mode (Cross-Origin-Resource-Policy;
# CORS reads work under COEP without it, measured). `*` rather than the reading origins: the lake
# is public, read-only and takes no credentials, and a static header cannot echo Origin, so no Vary
# is needed either.
# NEVER add ETag to the exposed headers. duckdb-wasm's httpfs sends If-Match as soon as it can read
# an ETag, and through its encodeURI bug (duckdb-wasm#2306) a malformed one, `%22<etag>%22`; that
# header needs a preflight, so every cross-origin reader that works today would then depend on the
# preflight Worker below, and without it ATTACH fails with a misleading `HTTP 404 Not Found`.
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

# Pages answers every OPTIONS with 405, so a cross-origin read that a browser preflights fails:
# a suffix range (bytes=-N) or If-None-Match in any browser, and every call from Python `requests`
# in Firefox, which preflights its script-set User-Agent (Chromium does not). On the Free plan only
# a Worker can answer 204, and a Workers route cannot match on method, so a route on the whole lake
# host would spend the 100k Worker requests a day on the reads themselves (an attach alone is ~24).
# So this rule moves only the OPTIONS requests to one path, and only that path is routed to the
# Worker: GET and HEAD never reach it. Cloudflare's docs do not say whether a Workers route is
# matched before or after a URL rewrite; measured on the apex, where the lake was first served, it
# is after: OPTIONS /catalog.duckdb got the Worker's 204. The Worker sets its own CORS headers and
# needs nothing from the response-header rule above; being keyed to the host, that rule may now
# reach a rewritten preflight as well, and can only `set` Allow-Origin to the value it already has.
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

# The trailing * is for query strings: a route matches the whole URL and a pattern cannot hold a
# query, and the rewrite above keeps the request's (catalog.duckdb?v=1 -> /cors-preflight?v=1).
resource "cloudflare_workers_route" "lake_cors_preflight" {
  zone_id = local.zone_id
  pattern = "${module.lake.hostname}/cors-preflight*"
  script  = cloudflare_workers_script.lake_cors_preflight.script_name
}
