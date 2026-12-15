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

# Each Postgres role tofu makes on the production branch, with a database of the same name that it
# owns: `catalog` for the lake's DuckLake catalog, `dbos` for the DBOS workers' system database.
# Bump a role's version to rewrite its .pgconn/<role>.env.
locals {
  pgconn = {
    catalog = { version = 1 }
    dbos    = { version = 1 }
  }
}

resource "neon_role" "pgconn" {
  provider = neon.org
  for_each = local.pgconn

  project_id = neon_project.duckdata.id
  branch_id  = neon_project.duckdata.branch.id
  name       = each.key
}

resource "neon_database" "pgconn" {
  provider = neon.org
  for_each = local.pgconn

  project_id = neon_project.duckdata.id
  branch_id  = neon_project.duckdata.branch.id
  name       = each.key
  owner_name = neon_role.pgconn[each.key].name
}

# The role's direct (unpooled) URI, password included, which is never written to the state: the
# catalog and DBOS both need a session of their own, which the pooler's transaction mode does not give.
ephemeral "neon_connection_uri" "pgconn" {
  provider = neon.org
  for_each = local.pgconn

  project_id = neon_project.duckdata.id
  branch_id  = neon_project.duckdata.branch.id
  role       = neon_role.pgconn[each.key].name
  database   = neon_database.pgconn[each.key].name
}

# Writes .pgconn/<role>.env (the repo root's, mode 0600): the URI parsed into libpq's PG* variables,
# for `uv run --env-file` or `set -a; . .pgconn/<role>.env`. Its triggers are all the state knows of
# it, so it is rewritten only on replacement: a version bump, a new role (a new password), or a
# missing file. A missing file's trigger is unknown until apply (timestamp() is), which plans the
# replacement, and resolves to "present", so the plan after it is clean.
resource "terraform_data" "pgconn" {
  for_each = local.pgconn

  triggers_replace = {
    version = each.value.version
    role    = neon_role.pgconn[each.key].id
    file    = fileexists("${path.root}/../.pgconn/${each.key}.env") ? "present" : (timestamp() == "" ? "missing" : "present")
  }

  provisioner "local-exec" {
    environment = {
      PGCONN_URI  = ephemeral.neon_connection_uri.pgconn[each.key].uri
      PGCONN_FILE = "${path.root}/../.pgconn/${each.key}.env"
    }
    interpreter = ["python3", "-I", "-c"]
    command     = <<-PY
      import os, shlex
      from urllib.parse import parse_qsl, unquote, urlsplit

      uri = urlsplit(os.environ["PGCONN_URI"])
      query = dict(parse_qsl(uri.query))
      libpq = {"sslmode": "PGSSLMODE", "channel_binding": "PGCHANNELBINDING"}
      if uri.scheme not in ("postgres", "postgresql") or query.keys() - libpq.keys():
          raise SystemExit(f"not a URI this knows how to parse: scheme {uri.scheme!r}, parameters {sorted(query)}")
      pg = {
          "PGHOST": uri.hostname or "",
          "PGPORT": str(uri.port or 5432),
          "PGUSER": unquote(uri.username or ""),
          "PGPASSWORD": unquote(uri.password or ""),
          "PGDATABASE": unquote(uri.path.removeprefix("/")),
      } | {libpq[key]: value for key, value in query.items()}
      if empty := [key for key, value in pg.items() if not value]:
          raise SystemExit(f"the URI has no {', '.join(empty)}")
      path = os.environ["PGCONN_FILE"]
      os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
      with os.fdopen(os.open(f"{path}.tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
          file.writelines(f"{key}={shlex.quote(value)}\n" for key, value in pg.items())
      os.replace(f"{path}.tmp", path)
    PY
  }
}
