# The lake's Postgres server and its roles, each with a connection file at the repo root's .pgconn/.
module "postgres" {
  source = "./modules/postgres"
  providers = {
    neon = neon.org
  }

  backend              = "neon"
  pgconn_file_location = "../.pgconn"
}

# Where these were before the module.
moved {
  from = neon_project.duckdata
  to   = module.postgres.neon_project.this[0]
}

moved {
  from = neon_role.pgconn
  to   = module.postgres.neon_role.this
}

moved {
  from = neon_database.pgconn
  to   = module.postgres.neon_database.this
}

moved {
  from = terraform_data.pgconn
  to   = module.postgres.terraform_data.pgconn
}
