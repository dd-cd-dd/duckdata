# infra

OpenTofu configuration for duckdata's Cloudflare and Neon accounts. `cf.tf` holds the `mallard.fish`
zone: seven Cloudflare Pages sites, each an instance of [`modules/pages_site`](modules/pages_site/README.md), plus the zone rules that make
the lake cacheable and readable cross-origin, and `us-proxy`, a Worker placed in the US that fetches
`https://<host>/<path>` for a request of `<us_proxy output><host>/<path>` (the Fannie Mae scraper's link
requests, when `FANNIE_MAE_PROXY` in `.env` holds that output). State is kept in the `tfstate` R2 bucket, which was
created by hand and is not managed here.

`postgres.tf` calls [`modules/postgres`](modules/postgres/README.md), the lake's Postgres server and the
roles below. With `backend = "neon"` (as here) the server is the `duckdata` organization's one Neon project,
`duckdata` (Postgres 18, `aws-eu-west-2`), which was made in the Neon console and imported. `providers.tf` pins the providers, sets the backend and
configures Neon twice, once per kind of Neon API key: `neon.org` and `neon.personal`.

```sh
set -a; . ./.env; set +a    # the Neon keys
pnpm exec tsc -p infra      # compile us-proxy.ts to us-proxy.js, which every plan reads
tofu -chdir=infra init
tofu -chdir=infra plan
```

## Required environment variables

| Variable | What it is for | Where it is consumed |
| --- | --- | --- |
| `CLOUDFLARE_API_TOKEN` | The Cloudflare API token that reads and changes every resource declared here. | `provider "cloudflare" {}` in `providers.tf` |
| `AWS_ACCESS_KEY_ID` | Access key id of the R2 S3 key pair that reads, writes and locks the state in `tfstate`. | `backend "s3"` in `providers.tf` |
| `AWS_SECRET_ACCESS_KEY` | Secret of that key pair. | `backend "s3"` in `providers.tf` |
| `TF_VAR_neon_org_api_key` | The duckdata organization's Neon API key, in `.env`. | `provider "neon"` `org` in `providers.tf` |
| `TF_VAR_neon_personal_api_key` | A personal Neon API key of an organization admin, in `.env`. | `provider "neon"` `personal` in `providers.tf` |

The key pair is the S3 form of the same API token: the access key id is the token's id and the
secret is the SHA-256 of the token's value. One token therefore needs R2 access to `tfstate` as well
as the Pages, DNS, ruleset and Workers permissions.

There is no default `neon` provider, so every Neon resource names the key it uses with
`provider = neon.org` or `provider = neon.personal`. The organization key covers the organization's
projects and everything in them. `neon_api_key`, `neon_org_api_key`, `neon_project_permission`, the
member roles and `neon_active_regions` need the personal key (an organization key reading regions
gets "Neon API key not allowed"). Both keys are ephemeral input variables, so
neither is written to the state or to a saved plan: `tofu apply` of a saved plan reads them from the
environment again.

Nothing else is needed. The root module's only input variables are the two Neon keys (the account
and zone ids are locals in `cf.tf`), the backend's region and endpoint are set in `providers.tf`, and no CI job runs
`tofu`. Any plan reads `us-proxy.js`, compiled from `us-proxy.ts` by `pnpm exec tsc -p infra`, and an
apply that writes a connection file runs `python3` (and, on `docker`, `docker compose`).

## Postgres roles and their connection files

`module "postgres"` in `postgres.tf` takes two inputs: `backend`, where the server runs (`neon`, or
`docker` for the repo's `compose.yaml`), and
`pgconn_file_location`, the directory the connection files go in (`../.pgconn`, relative to `infra/`, so the
repo root's `.pgconn/`). `local.roles` in the module lists the Postgres roles the backend makes, each
with a database of the same name that it owns: `catalog`, for the lake's DuckLake catalog. For each
role, `tofu apply` writes `.pgconn/<role>.env` (gitignored, mode 0600): libpq's `PGHOST`, `PGPORT`,
`PGUSER`, `PGPASSWORD`, `PGDATABASE`, `PGSSLMODE` and (on Neon) `PGCHANNELBINDING`, parsed by a `local-exec`
from the role's direct connection URI. On Neon the URI comes from the ephemeral `neon_connection_uri`,
so the password is in that file and nowhere in the state. On `docker` the module runs
`docker compose up --wait` from the repo root, makes each role and database with `psql` in the
container, and writes `localhost`, `.env`'s `PGPORT` and `PGSSLMODE=disable`; the password is a
`random_password`, so the state holds it (see [the module](modules/postgres/README.md#the-docker-backend)).

```sh
(set -a; . .pgconn/catalog.env; set +a; psql -c 'select current_user')    # or uv run --env-file .pgconn/catalog.env
```

The state holds only the `terraform_data.pgconn` resource that writes a file, so a file is rewritten
only when that resource is replaced: when its role's `version` in `local.roles` is bumped, when its
role is replaced (a new role has a new password), or when the file is missing, so the next `tofu apply`
on a fresh checkout or after `rm .pgconn/catalog.env` writes it. A bump rewrites the file from the
server's current password; it does not rotate the password. Add a role by adding a key to `local.roles`.
