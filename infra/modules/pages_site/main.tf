# One static site: a Pages project, the proxied CNAME that points a hostname at it, and that
# hostname attached to the project as its custom domain.

# Direct upload: no source and no build_config, so Cloudflare builds nothing and the project serves
# only what `wrangler pages deploy --branch=main` uploads (main is the production branch, so that
# deployment is the one the custom domain serves).
resource "cloudflare_pages_project" "this" {
  account_id        = var.account_id
  name              = var.project_name
  production_branch = "main"
}

# The target is .subdomain, not "<name>.pages.dev": pages.dev names are global, so a project can be
# given a suffixed one. Proxied because a zone rule (cache, headers, rewrite) only sees a request
# that comes through the zone; ttl 1 means automatic, which is what a proxied record has.
resource "cloudflare_dns_record" "this" {
  zone_id = var.zone_id
  name    = var.hostname
  type    = "CNAME"
  content = cloudflare_pages_project.this.subdomain
  ttl     = 1
  proxied = true
}

# After its CNAME: nothing else orders the two, and created in that order the domain verified. The
# provider does not wait for that: the first notebook domain read `error` ("Domain is incorrectly
# configured") for a minute after its apply, then `pending` while its certificate was issued, and
# `active` within 5 minutes. On destroy the order reverses, so the domain is detached first.
resource "cloudflare_pages_domain" "this" {
  account_id   = cloudflare_pages_project.this.account_id
  project_name = cloudflare_pages_project.this.name
  name         = var.hostname
  depends_on   = [cloudflare_dns_record.this]
}
