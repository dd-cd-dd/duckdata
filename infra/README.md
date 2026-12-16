# infra

OpenTofu for duckdata's Cloudflare zone (`cf.tf`) and its Postgres (`postgres.tf`). State is in the
`tfstate` R2 bucket.

```sh
set -a; . ./.env; set +a
pnpm exec tsc -p infra      # us-proxy.ts to us-proxy.js, which every plan reads
tofu -chdir=infra init
tofu -chdir=infra plan
```

| Variable | For |
| --- | --- |
| `CLOUDFLARE_API_TOKEN` | The Cloudflare provider. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | The state bucket: the same token's id, and the SHA-256 of its value. |
| `TF_VAR_neon_org_api_key` | `neon.org`, the organization's Neon key. |
| `TF_VAR_neon_personal_api_key` | `neon.personal`, an organization admin's own Neon key. |

## Cloudflare

Seven Pages sites on `mallard.fish`, one [`modules/pages_site`](modules/pages_site/README.md) each
(`tofu output sites`), the zone rules that make the lake cacheable and readable cross-origin, and
`us-proxy`, a Worker placed in the US that fetches `https://<host>/<path>` for a request of
`<tofu output -raw us_proxy><host>/<path>`.

## Postgres

[`modules/postgres`](modules/postgres/README.md) makes the `catalog` role and database, on Neon or on
the repo's `compose.yaml`, and writes its connection to `.pgconn/catalog.conf`, a libpq service file
that `.env` names:

```sh
PGSERVICEFILE=.pgconn/catalog.conf
PGSERVICE=catalog
```
