# The docker backend: `docker compose up --wait` of the repo's compose.yaml (service postgres, on
# localhost), and `down` on destroy, which leaves duckdata/postgres. The project name is compose's
# default, the repo directory's, so this is the server `just postgres` starts; .env is named so that
# editing it (a new PGPORT, say) updates the server.
resource "docker_compose" "this" {
  count = var.backend == "docker" ? 1 : 0

  config_paths = ["${path.module}/../../../compose.yaml"]
  env_files    = ["${path.module}/../../../.env"]
  wait         = true
}

# Each role and its database, made by psql in the container: over its socket as its PGUSER, the
# superuser, so no credentials pass through here. Destroying one drops both. The input is the compose
# project, kept for the destroy provisioner, which can read only `self`.
resource "terraform_data" "docker_database" {
  for_each = var.backend == "docker" ? local.roles : {}

  input = docker_compose.this[0].project_name

  provisioner "local-exec" {
    command = <<-SH
      docker compose -p ${self.input} exec -T postgres psql -v ON_ERROR_STOP=1 <<SQL
      CREATE ROLE "${each.key}" LOGIN;
      CREATE DATABASE "${each.key}" OWNER "${each.key}";
      SQL
    SH
  }

  provisioner "local-exec" {
    when    = destroy
    command = <<-SH
      docker compose -p ${self.input} exec -T postgres psql -v ON_ERROR_STOP=1 <<SQL
      DROP DATABASE IF EXISTS "${each.key}" WITH (FORCE);
      DROP ROLE IF EXISTS "${each.key}";
      SQL
    SH
  }
}

# The state holds these, unlike Neon's, which the server keeps: a role's password cannot be read back
# from Postgres. Alphanumeric, so it goes into a URI and into SQL as it is.
resource "random_password" "docker" {
  for_each = terraform_data.docker_database

  length  = 32
  special = false
}

# Sets the role's password. Its triggers are all that the role's file is written from, so a new
# database, password or port (PGPORT in compose's .env) sets the password again and, by this
# resource's new id, rewrites the file. The shell puts the password in psql's input, so it is in no
# command line.
resource "terraform_data" "docker_password" {
  for_each = terraform_data.docker_database

  triggers_replace = {
    database = each.value.id
    uri      = "postgresql://${each.key}:${random_password.docker[each.key].result}@localhost:${regex("(?m)^PGPORT=([0-9]+)$", file(docker_compose.this[0].env_files[0]))[0]}/${each.key}?sslmode=disable"
  }

  provisioner "local-exec" {
    environment = { PGCONN_PASSWORD = random_password.docker[each.key].result }
    command     = <<-SH
      docker compose -p ${docker_compose.this[0].project_name} exec -T postgres psql -v ON_ERROR_STOP=1 <<SQL
      ALTER ROLE "${each.key}" PASSWORD '$PGCONN_PASSWORD';
      SQL
    SH
  }
}
