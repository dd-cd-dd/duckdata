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
    file    = fileexists("${var.pgconn_file_location}/${each.key}.conf") ? "present" : (timestamp() == "" ? "missing" : "present")
  }

  provisioner "local-exec" {
    environment = {
      PGCONN_URI  = var.backend == "neon" ? ephemeral.neon_connection_uri.this[each.key].uri : terraform_data.docker_password[each.key].triggers_replace.uri
      PGCONN_FILE = "${var.pgconn_file_location}/${each.key}.conf"
      PGCONN_ROLE = each.key
    }
    interpreter = ["python3", "-I", "-c"]
    command     = <<-PY
      import os
      from urllib.parse import parse_qsl, unquote, urlsplit

      uri = urlsplit(os.environ["PGCONN_URI"])
      query = dict(parse_qsl(uri.query))
      if uri.scheme not in ("postgres", "postgresql") or query.keys() - {"sslmode", "channel_binding"}:
          raise SystemExit(f"not a URI this knows how to parse: scheme {uri.scheme!r}, parameters {sorted(query)}")
      pg = {
          "host": uri.hostname or "",
          "port": str(uri.port or 5432),
          "user": unquote(uri.username or ""),
          "password": unquote(uri.password or ""),
          "dbname": unquote(uri.path.removeprefix("/")),
      } | query
      if empty := [key for key, value in pg.items() if not value]:
          raise SystemExit(f"the URI has no {', '.join(empty)}")
      if unwritable := [key for key, value in pg.items() if value != value.strip() or "\n" in value]:
          raise SystemExit(f"a service file cannot hold the {', '.join(unwritable)} of this URI")
      path = os.environ["PGCONN_FILE"]
      os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
      with os.fdopen(os.open(f"{path}.tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
          file.write(f"[{os.environ['PGCONN_ROLE']}]\n")
          file.writelines(f"{key}={value}\n" for key, value in pg.items())
      os.replace(f"{path}.tmp", path)
    PY
  }
}
