# postgres

A Postgres role and a database of the same name for each key of `local.roles`, and
`<pgconn_file_location>/<role>.conf`: a libpq service file whose one service, `<role>`, connects as
that role (`PGSERVICEFILE=<file> PGSERVICE=<role>`).

| Variable | Purpose |
| --- | --- |
| `backend` | `neon`, duckdata's Neon project, or `docker`, the repo's `compose.yaml`. |
| `pgconn_file_location` | The directory the files go in, relative to the root module. |

A file is rewritten when it is missing, when its role's `version` is bumped, or when the role or
its password is replaced.

On `docker` the passwords are in the state, and the root still needs a `neon` provider block.
