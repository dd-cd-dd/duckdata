# postgres

The lake's Postgres server, the roles in `local.roles` (each owning a database of its name), and one
libpq connection file per role, `<pgconn_file_location>/<role>.env`. See
[Postgres roles and their connection files](../../README.md#postgres-roles-and-their-connection-files).

## Variables

Both are required: neither has a default, and neither accepts `null`.

| Name | Type | Default | Purpose |
| --- | --- | --- | --- |
| `backend` | `string` | none | Where the server runs. `neon`: duckdata's Neon project, its roles and databases on the `production` branch. |
| `pgconn_file_location` | `string` | none | The directory the `<role>.env` files are written to: absolute, or relative to the root module's directory (not this one's). |

The module takes the `neon` provider, which the root passes as `providers = { neon = neon.org }`.

## Outputs

| Name | Purpose |
| --- | --- |
| `pgconn_files` | Each role's connection file, by role, as an absolute path. |

## Adding a backend

Gate its resources on `var.backend`, as `neon.tf` does with `count` and `for_each`, add it to the
`backend` validation, and merge its roles' ids and connection URIs into `local.role_ids` and
`local.uris` in `main.tf`. `terraform_data.pgconn` writes the files from those, whichever backend made them.
