# infra

OpenTofu configuration for duckdata's Cloudflare and Neon accounts. `cf.tf` holds the `mallard.fish`
zone: seven Cloudflare Pages sites, each an instance of [`modules/pages_site`](modules/pages_site/README.md), plus the zone rules that make
the lake cacheable and readable cross-origin, and `us-proxy`, a Worker placed in the US that fetches
`https://<host>/<path>` for a request of `<us_proxy output><host>/<path>` (the Fannie Mae scraper's link
requests, when `FANNIE_MAE_PROXY` in `.env` holds that output). State is kept in the `tfstate` R2 bucket, which was
created by hand and is not managed here.

`neon.tf` holds the `duckdata` organization's one Neon project, `duckdata` (Postgres 18, `aws-eu-west-2`),
which was made in the Neon console and imported. `providers.tf` pins both providers and sets the backend.

```sh
tofu -chdir=infra init
just us-proxy        # compile us-proxy.ts and plan the proxy alone; `just us-proxy apply` deploys it
tofu -chdir=infra plan
```

## Required environment variables

| Variable | What it is for | Where it is consumed |
| --- | --- | --- |
| `CLOUDFLARE_API_TOKEN` | The Cloudflare API token that reads and changes every resource declared here. | `provider "cloudflare" {}` in `providers.tf` |
| `AWS_ACCESS_KEY_ID` | Access key id of the R2 S3 key pair that reads, writes and locks the state in `tfstate`. | `backend "s3"` in `providers.tf` |
| `AWS_SECRET_ACCESS_KEY` | Secret of that key pair. | `backend "s3"` in `providers.tf` |
| `NEON_API_KEY` | The Neon organization API key, `NEON_ORG_API_KEY` in `.env` (`export NEON_API_KEY=$NEON_ORG_API_KEY`). | `provider "neon" {}` in `providers.tf` |

The key pair is the S3 form of the same API token: the access key id is the token's id and the
secret is the SHA-256 of the token's value. One token therefore needs R2 access to `tfstate` as well
as the Pages, DNS, ruleset and Workers permissions.

The organization key covers most Neon resources. `neon_api_key`, `neon_org_api_key`,
`neon_project_permission`, the member roles and `neon_active_regions` need a personal key instead:
`NEON_PERSONAL_API_KEY` in `.env`, given to a second, aliased `neon` provider as `api_key`.

Nothing else is needed. The root module takes no input variables (the account and zone ids are
locals in `cf.tf`), the backend's region and endpoint are set in `providers.tf`, and no CI job runs
`tofu`. Any plan reads `us-proxy.js`, which `just us-proxy` compiles from `us-proxy.ts` before its own
plan, targeted at the proxy's three resources.
