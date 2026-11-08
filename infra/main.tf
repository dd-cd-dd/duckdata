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
