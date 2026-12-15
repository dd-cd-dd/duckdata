module "postgres" {
  source = "./modules/postgres"
  providers = {
    neon = neon.org
  }

  backend              = "neon"
  pgconn_file_location = "../.pgconn"
}
