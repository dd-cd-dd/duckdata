# infra

OpenTofu configuration for the `mallard.fish` zone: six Cloudflare Pages sites, each an instance of
[`modules/pages_site`](modules/pages_site/README.md), plus the zone rules and the Worker that make
the lake cacheable and readable cross-origin, and `us-proxy`, a Worker placed in the US that fetches
`https://<host>/<path>` for a request of `<us_proxy output><host>/<path>` (the Fannie Mae scraper's link
requests, when `FANNIE_MAE_PROXY` in `.env` holds that output). State is kept in the `tfstate` R2 bucket, which was
created by hand and is not managed here.

```sh
tofu -chdir=infra init
just us-proxy        # compile us-proxy.ts and plan the proxy alone; `just us-proxy apply` deploys it
tofu -chdir=infra plan
```

## Required environment variables

| Variable | What it is for | Where it is consumed |
| --- | --- | --- |
| `CLOUDFLARE_API_TOKEN` | The Cloudflare API token that reads and changes every resource declared here. | `provider "cloudflare" {}` in `backend.tf` |
| `AWS_ACCESS_KEY_ID` | Access key id of the R2 S3 key pair that reads, writes and locks the state in `tfstate`. | `backend "s3"` in `backend.tf` |
| `AWS_SECRET_ACCESS_KEY` | Secret of that key pair. | `backend "s3"` in `backend.tf` |

The key pair is the S3 form of the same API token: the access key id is the token's id and the
secret is the SHA-256 of the token's value. One token therefore needs R2 access to `tfstate` as well
as the Pages, DNS, ruleset and Workers permissions.

Nothing else is needed. The root module takes no input variables (the account and zone ids are
locals in `main.tf`), the backend's region and endpoint are set in `backend.tf`, and no CI job runs
`tofu`. Any plan reads `us-proxy.js`, which `just us-proxy` compiles from `us-proxy.ts` before its own
plan, targeted at the proxy's three resources.
