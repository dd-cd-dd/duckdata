resource "cloudflare_pages_project" "this" {
  account_id        = var.account_id
  name              = var.project_name
  production_branch = "main"
}

resource "cloudflare_dns_record" "this" {
  zone_id = var.zone_id
  name    = var.hostname
  type    = "CNAME"
  content = cloudflare_pages_project.this.subdomain
  ttl     = 1
  proxied = true
}

resource "cloudflare_pages_domain" "this" {
  account_id   = cloudflare_pages_project.this.account_id
  project_name = cloudflare_pages_project.this.name
  name         = var.hostname
  depends_on   = [cloudflare_dns_record.this]
}
