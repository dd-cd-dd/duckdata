# postgres

The lake's Postgres server, the roles in `local.roles` (each owning a database of its name), and one
libpq connection file per role, `<pgconn_file_location>/<role>.env`. See
[Postgres roles and their connection files](../../README.md#postgres-roles-and-their-connection-files).

## Variables

Both are required: neither has a default, and neither accepts `null`.

| Name | Type | Default | Purpose |
| --- | --- | --- | --- |
| `backend` | `string` | none | Where the server runs. `neon`: duckdata's Neon project, its roles and databases on the `production` branch. `docker`: the repo's `compose.yaml`, from the repo root (its `.env` and `duckdata/postgres`). |
| `pgconn_file_location` | `string` | none | The directory the `<role>.env` files are written to: absolute, or relative to the root module's directory (not this one's). |

The module takes the `neon` provider, which the root passes as `providers = { neon = neon.org }`,
and the root's default `docker` and `random`. tofu configures `neon` whichever the backend, so a root
on `docker` still needs one (any `api_key`: it is never called); `docker` connects only when used.

## The docker backend

`docker_compose.this` is `docker compose up --wait` of the repo's `compose.yaml`, under compose's
default project name (the repo directory's, so the server `just postgres` starts), and `down` on
destroy, which leaves `duckdata/postgres`. `docker_database` makes each role and its database, and
`docker_password` sets the role's password, both with SQL piped to `docker compose exec postgres psql`,
which runs as the container's `PGUSER` (the superuser) over its socket. The URI is `localhost` on
`.env`'s `PGPORT`, with `sslmode=disable`, fed to the same file writer as Neon's. Unlike Neon, the
password is a `random_password`, so it is in the state.

Replacing `random_password.docker`, or a new `PGPORT`, sets the password again and rewrites the file;
the database stays. Destroying a role's `docker_database` drops the database and the role; making one
fails, as on Neon, if the server already has a role or database of that name. The state does not see
the server: a stopped server, or a data directory wiped by `just clean-slate`, plans no change. Start
it with `just postgres`; after a wipe, `tofu apply -replace` the role's `docker_database`.

## Adding a backend

Gate its resources on `var.backend`, as `neon.tf` and `docker.tf` do with `count` and `for_each`, add
it to the `backend` validation, and give `terraform_data.pgconn` in `main.tf` its two values for a
role: an id that changes with the role's password, and the connection URI.
