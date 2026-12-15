# Made in the Neon console, then imported.
resource "neon_project" "duckdata" {
  provider = neon.org

  name                      = "duckdata"
  org_id                    = "org-flat-water-01106698"
  region_id                 = "aws-eu-west-2"
  pg_version                = 18
  history_retention_seconds = 21600
  branch                    = { name = "production" }
  database_name             = "neondb"
  database_user             = "neondb_owner"
}
