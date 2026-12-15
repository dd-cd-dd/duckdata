# infra

OpenTofu configuration for duckdata's Cloudflare and Neon accounts. `cf.tf` holds the `mallard.fish`
zone: seven Cloudflare Pages sites, each an instance of [`modules/pages_site`](modules/pages_site/README.md), plus the zone rules that make
the lake cacheable and readable cross-origin, and `us-proxy`, a Worker placed in the US that fetches
`https://<host>/<path>` for a request of `<us_proxy output><host>/<path>` (the Fannie Mae scraper's link
requests, when `FANNIE_MAE_PROXY` in `.env` holds that output). State is kept in the `tfstate` R2 bucket, which was
created by hand and is not managed here.

`neon.tf` holds the `duckdata` organization's one Neon project, `duckdata` (Postgres 18, `aws-eu-west-2`),
which was made in the Neon console and imported. `providers.tf` pins both providers, sets the backend and
configures Neon twice, once per kind of Neon API key: `neon.org` and `neon.personal`.

```sh
just tofu init
just us-proxy        # compile us-proxy.ts and plan the proxy alone; `just us-proxy apply` deploys it
just tofu plan       # tofu -chdir=infra plan, with the Neon keys from .env
```

## Required environment variables

| Variable | What it is for | Where it is consumed |
| --- | --- | --- |
| `CLOUDFLARE_API_TOKEN` | The Cloudflare API token that reads and changes every resource declared here. | `provider "cloudflare" {}` in `providers.tf` |
| `AWS_ACCESS_KEY_ID` | Access key id of the R2 S3 key pair that reads, writes and locks the state in `tfstate`. | `backend "s3"` in `providers.tf` |
| `AWS_SECRET_ACCESS_KEY` | Secret of that key pair. | `backend "s3"` in `providers.tf` |
| `NEON_ORG_API_KEY` | The duckdata organization's Neon API key, in `.env`. `just tofu` passes it as `TF_VAR_neon_org_api_key`. | `provider "neon"` `org` in `providers.tf` |
| `NEON_PERSONAL_API_KEY` | A personal Neon API key of an organization admin, in `.env`. `just tofu` passes it as `TF_VAR_neon_personal_api_key`. | `provider "neon"` `personal` in `providers.tf` |

The key pair is the S3 form of the same API token: the access key id is the token's id and the
secret is the SHA-256 of the token's value. One token therefore needs R2 access to `tfstate` as well
as the Pages, DNS, ruleset and Workers permissions.

There is no default `neon` provider, so every Neon resource names the key it uses with
`provider = neon.org` or `provider = neon.personal`. The organization key covers the organization's
projects and everything in them. `neon_api_key`, `neon_org_api_key`, `neon_project_permission`, the
member roles and `neon_active_regions` need the personal key (an organization key reading regions
gets "Neon API key not allowed"). Both keys are ephemeral input variables, so
neither is written to the state or to a saved plan, and `tofu apply` of a saved plan needs them set
again (`just tofu apply <plan>` does that).

Nothing else is needed. The root module's only input variables are the two Neon keys (the account
and zone ids are locals in `cf.tf`), the backend's region and endpoint are set in `providers.tf`, and no CI job runs
`tofu`. Any plan reads `us-proxy.js`, which `just us-proxy` compiles from `us-proxy.ts` before its own
plan, targeted at the proxy's three resources.
