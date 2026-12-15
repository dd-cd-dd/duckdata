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

moved {
  from = module.site
  to   = module.sites["site"]
}

moved {
  from = module.lake
  to   = module.sites["lake"]
}

moved {
  from = module.console
  to   = module.sites["console"]
}

moved {
  from = module.chart
  to   = module.sites["chart"]
}

moved {
  from = module.mcp
  to   = module.sites["mcp"]
}

moved {
  from = module.notebook
  to   = module.sites["notebook"]
}

moved {
  from = module.docs
  to   = module.sites["docs"]
}
