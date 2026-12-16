resource "docker_compose" "this" {
  count = var.backend == "docker" ? 1 : 0

  config_paths = ["${path.module}/../../../compose.yaml"]
  env_files    = ["${path.module}/../../../.env"]
  wait         = true
}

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

resource "random_password" "docker" {
  for_each = terraform_data.docker_database

  length  = 32
  special = false
}

resource "terraform_data" "docker_password" {
  for_each = terraform_data.docker_database

  triggers_replace = {
    database = each.value.id
    uri      = "postgresql://${each.key}:${random_password.docker[each.key].result}@localhost:${regex("(?m)^POSTGRES_PORT=([0-9]+)$", file(docker_compose.this[0].env_files[0]))[0]}/${each.key}?sslmode=disable"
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
