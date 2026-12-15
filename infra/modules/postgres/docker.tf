# The docker backend: the repo's compose.yaml (service postgres, on localhost), brought up from the
# repo root as `just postgres` does, so with its .env and duckdata/postgres. Each role and its
# database are made by psql in the container, over its socket as its PGUSER, which compose.yaml
# sets from .env: the superuser, so no credentials pass through here.
locals {
  compose_dir = abspath("${path.module}/../../..")
  # compose.yaml takes the port from .env, so the connection files do too. Read only for this backend.
  compose_port = var.backend == "docker" ? try(one(regexall("(?m)^PGPORT=['\"]?([0-9]+)['\"]?\\s*$", file("${local.compose_dir}/.env")))[0], "") : ""
}

# `docker compose up --wait`, and `down` on destroy, which leaves duckdata/postgres. .env is named so
# that editing it (a new PGPORT, say) updates the server; the project name is compose's default, the
# repo directory's, so this is the same server `just postgres` starts.
resource "docker_compose" "this" {
  count = var.backend == "docker" ? 1 : 0

  config_paths = ["${local.compose_dir}/compose.yaml"]
  env_files    = ["${local.compose_dir}/.env"]
  wait         = true

  lifecycle {
    precondition {
      condition     = local.compose_port != ""
      error_message = "${local.compose_dir}/.env sets no PGPORT=<number>, which compose.yaml needs."
    }
  }
}

# The state holds these, unlike Neon's, which the server keeps: a role's password cannot be read back
# from Postgres. Alphanumeric, so it goes into a URI and a psql variable as it is.
resource "random_password" "docker" {
  for_each = var.backend == "docker" ? local.roles : {}

  length  = 32
  special = false
}

# A new password replaces the role, which sets it and so rewrites the file; the database stays. The
# role is dropped with its database, below: it cannot be dropped while it owns one.
resource "terraform_data" "docker_role" {
  for_each = var.backend == "docker" ? local.roles : {}

  triggers_replace = { project = docker_compose.this[0].id, role = each.key }

  lifecycle {
    replace_triggered_by = [random_password.docker[each.key]]
  }

  provisioner "local-exec" {
    environment = { PGCONN_PASSWORD = random_password.docker[each.key].result }
    command     = <<-SH
      docker compose -p '${self.triggers_replace.project}' exec -T -e PGCONN_PASSWORD postgres \
        psql -X -q -v ON_ERROR_STOP=1 -v role='${self.triggers_replace.role}' <<'SQL'
      \getenv password PGCONN_PASSWORD
      SELECT format('CREATE ROLE %I', :'role') WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'role') \gexec
      ALTER ROLE :"role" LOGIN PASSWORD :'password';
      SQL
    SH
  }
}

resource "terraform_data" "docker_database" {
  for_each = var.backend == "docker" ? local.roles : {}

  triggers_replace = { project = docker_compose.this[0].id, role = terraform_data.docker_role[each.key].triggers_replace.role }

  provisioner "local-exec" {
    command = <<-SH
      docker compose -p '${self.triggers_replace.project}' exec -T postgres \
        psql -X -q -v ON_ERROR_STOP=1 -v role='${self.triggers_replace.role}' <<'SQL'
      SELECT format('CREATE DATABASE %I OWNER %I', :'role', :'role') WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'role') \gexec
      ALTER DATABASE :"role" OWNER TO :"role";
      SQL
    SH
  }

  provisioner "local-exec" {
    when    = destroy
    command = <<-SH
      docker compose -p '${self.triggers_replace.project}' exec -T postgres \
        psql -X -q -v ON_ERROR_STOP=1 -v role='${self.triggers_replace.role}' <<'SQL'
      DROP DATABASE IF EXISTS :"role" WITH (FORCE);
      DROP ROLE IF EXISTS :"role";
      SQL
    SH
  }
}
