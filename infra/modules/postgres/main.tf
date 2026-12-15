# Each Postgres role the backend makes, with a database of the same name that it owns: `catalog` for
# the lake's DuckLake catalog. Bump a role's version to rewrite its <role>.env. Both backends make
# the same roles, so the list lives here rather than with the caller.
locals {
  roles = {
    catalog = { version = 1 }
  }

  # What the file writer takes from the backend, by role: an id that changes when the role (and so
  # its password) is replaced, and the role's connection URI. Only one backend's maps are non-empty;
  # docker's port comes from .env, so a new one rewrites the files.
  role_ids = merge(
    { for key, role in neon_role.this : key => role.id },
    { for key, role in terraform_data.docker_role : key => "${role.id}@${local.compose_port}" },
  )
  uris = merge(
    { for key, conn in ephemeral.neon_connection_uri.this : key => conn.uri },
    { for key, db in terraform_data.docker_database : key => "postgresql://${key}:${random_password.docker[key].result}@localhost:${local.compose_port}/${db.triggers_replace.role}?sslmode=disable" },
  )

  dir = startswith(var.pgconn_file_location, "/") ? var.pgconn_file_location : "${path.root}/${var.pgconn_file_location}"
}

# Writes <dir>/<role>.env (mode 0600): the URI parsed into libpq's PG* variables, for
# `uv run --env-file` or `set -a; . <role>.env`. Its triggers are all the state knows of it, so it
# is rewritten only on replacement: a version bump, a new role (a new password), or a missing file.
# A missing file's trigger is unknown until apply (timestamp() is), which plans the replacement, and
# resolves to "present", so the plan after it is clean.
resource "terraform_data" "pgconn" {
  for_each = local.roles

  triggers_replace = {
    version = each.value.version
    role    = local.role_ids[each.key]
    file    = fileexists("${local.dir}/${each.key}.env") ? "present" : (timestamp() == "" ? "missing" : "present")
  }

  provisioner "local-exec" {
    environment = {
      PGCONN_URI  = local.uris[each.key]
      PGCONN_FILE = "${local.dir}/${each.key}.env"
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
