locals {
  roles = {
    catalog = { version = 1 }
  }
}

resource "terraform_data" "pgconn" {
  for_each = local.roles

  triggers_replace = {
    version = each.value.version
    role    = var.backend == "neon" ? neon_role.this[each.key].id : terraform_data.docker_password[each.key].id
    file    = fileexists("${var.pgconn_file_location}/${each.key}.env") ? "present" : (timestamp() == "" ? "missing" : "present")
  }

  provisioner "local-exec" {
    environment = {
      PGCONN_URI  = var.backend == "neon" ? ephemeral.neon_connection_uri.this[each.key].uri : terraform_data.docker_password[each.key].triggers_replace.uri
      PGCONN_FILE = "${var.pgconn_file_location}/${each.key}.env"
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
