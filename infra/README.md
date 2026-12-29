# infra

OpenTofu for duckdata's Cloudflare zone (`cf.tf`), its Postgres (`postgres.tf`) and its deployment CI
(`ci.tf`). State is in the `tfstate` R2 bucket.

```sh
set -a; . ./.env; set +a
pnpm exec tsc -p infra      # us-proxy.ts and mcp-sidebar.ts to .js, which every plan reads
tofu -chdir=infra init
tofu -chdir=infra plan
```

| Variable | For |
| --- | --- |
| `CLOUDFLARE_API_TOKEN` | The Cloudflare provider. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | The state bucket: the same token's id, and the SHA-256 of its value. |
| `TF_VAR_neon_org_api_key` | `neon.org`, the organization's Neon key. |
| `TF_VAR_neon_personal_api_key` | `neon.personal`, an organization admin's own Neon key. |
| `TF_VAR_github_token` | The GitHub provider: a fine-grained token of `dd-cd-dd` for the `duckdata` repository, with Administration and Environments read and write. |

## Cloudflare

Seven Pages sites on `mallard.fish`, one [`modules/pages_site`](modules/pages_site/README.md) each
(`tofu output sites`), the zone rules that make the lake cacheable and readable cross-origin, and
`us-proxy`, a Worker placed in the US that fetches `https://<host>/<path>` for a request of
`<tofu output -raw us_proxy><host>/<path>`.

`mcp-sidebar`, the duckdata sidebar's MCP server, is a Worker on the zone route
`mcp.mallard.fish/`, the root path alone, in front of the `mcp` Pages site, which serves every
other path (`tofu output mcp_sidebar` is the connector URL). It lists `open-duckdata`, which opens the sidebar, and serves its `ui://` page,
which it imports as `./sidebar.html`: apps/mcp-sidebar's one-file build, uploaded beside it as a
text module. The sidebar offers the lake's tools itself and draws their answers, charts included.
To deploy it alone and try it locally (wrangler reads the page from a copy beside the script,
which git ignores):

```sh
pnpm exec vp run mcp-sidebar#build && pnpm exec tsc -p infra
tofu -chdir=infra apply -target=cloudflare_workers_script.mcp_sidebar -target=cloudflare_workers_route.mcp_sidebar
cp apps/mcp-sidebar/dist/sidebar.html infra/ && cd infra && pnpm exec wrangler dev mcp-sidebar.js --compatibility-date 2026-10-01
```

The `mcp` Pages site behind it now serves only static files the sidebar fetches: DuckDB's engine
and extensions under `/duckdb/` and the docs' markdown under `/kb/`. The old connectors
(`/mcp/`, `/mcp-inline/`, `/mcp-nocsp/` and their siblings) were taken down on 2026-12-18 by
deploying just those two folders of apps/dd-mcp's build, plus `404.html` and a `_headers` without
the MCP entries, to the project's `main` branch. All earlier deployments, previews included,
were deleted at the same time. A full apps/dd-mcp deploy would bring the old connectors back:
`just deploy mcp` deploys those two folders, `404.html` and the build's `_headers`.

## Deployment CI

Pushing the tag `pages-<site>` to GitHub deploys that site at the tagged commit
(`.github/workflows/pages.yml` runs `just deploy <site>`); moving the tag deploys another commit:

```sh
git tag -f pages-docs && git push -f github pages-docs
```

GitHub runs the tagged commit's own workflow, so a tag on a commit from before the workflow starts
nothing, and so does pushing a tag that has not moved: to deploy the same commit again, run its run
again (`gh run rerun`).

`ci.tf` makes what that needs:

- `duckdata-ci`, a Cloudflare token that may write the account's Pages projects and read the
  objects of the `tfstate` bucket. The workflow reads the state as JSON for its `sites` output, to
  know the sites and their URLs: it does not run tofu. The token can read all of the state, the
  US proxy's token and its own value included.
- A ruleset under which only the repository's admin may create, move or delete a `pages-*` tag.
- The `pages` environment, which admits only runs on a `pages-*` tag and holds the token
  (`CLOUDFLARE_API_TOKEN`), the account's id and the token's S3 credentials for the bucket.

The lake has no tag: publishing it reads the catalog, whose password is not in the state
(`just publish-lake`). A deploy of `mcp` is the files the sidebar fetches, as above, and serves
DuckDB's engine under the checkout's duckdb-wasm version alone: after a change of that version the
`mcp-sidebar` Worker, which asks for its own build's, is applied with it. To replace the token,
`tofu -chdir=infra apply -replace=cloudflare_account_token.ci`, which also sets the environment's
secrets to the new one.

Every plan reads the ruleset and the environment, so `TF_VAR_github_token` must be a token of the
repository's admin. To work on the rest without one, give any value and leave the two out, and
with them all that hangs off the environment:
`-exclude=github_repository_ruleset.pages_tags -exclude=github_repository_environment.pages`.

## Postgres

[`modules/postgres`](modules/postgres/README.md) makes the `catalog` role and database, on Neon or on
the repo's `compose.yaml`, and writes its connection to `.pgconn/catalog.conf`, a libpq service file
that `.env` names:

```sh
PGSERVICEFILE=.pgconn/catalog.conf
PGSERVICE=catalog
```
