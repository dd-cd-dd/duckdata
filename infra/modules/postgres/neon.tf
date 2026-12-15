# The neon backend: duckdata's one Neon project, made in the Neon console and imported, with each
# role and its database on the production branch.
resource "neon_project" "this" {
  count = var.backend == "neon" ? 1 : 0

  name                      = "duckdata"
  org_id                    = "org-flat-water-01106698"
  region_id                 = "aws-eu-west-2"
  pg_version                = 18
  history_retention_seconds = 21600
  branch                    = { name = "production" }
  database_name             = "neondb"
  database_user             = "neondb_owner"
}

resource "neon_role" "this" {
  for_each = var.backend == "neon" ? local.roles : {}

  project_id = neon_project.this[0].id
  branch_id  = neon_project.this[0].branch.id
  name       = each.key
}

resource "neon_database" "this" {
  for_each = var.backend == "neon" ? local.roles : {}

  project_id = neon_project.this[0].id
  branch_id  = neon_project.this[0].branch.id
  name       = each.key
  owner_name = neon_role.this[each.key].name
}

# The role's direct (unpooled) URI, password included, which is never written to the state: the
# catalog needs a session of its own, which the pooler's transaction mode does not give.
ephemeral "neon_connection_uri" "this" {
  for_each = var.backend == "neon" ? local.roles : {}

  project_id = neon_project.this[0].id
  branch_id  = neon_project.this[0].branch.id
  role       = neon_role.this[each.key].name
  database   = neon_database.this[each.key].name
}
