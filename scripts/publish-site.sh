#!/usr/bin/env bash
# Publish the landing page to the duckdata-site Pages project (production, https://mallard.fish).
# site/ is deployed as it is committed: plain HTML with its styles inline, no build step. It holds
# neither the console (duckdata-console, scripts/publish-console.sh) nor the lake (duckdata-lake,
# scripts/publish-lake.sh), which each have a project and a host of their own.
# site/404.html is load-bearing: without it Pages answers a missing path with index.html and a
# 200. Requires CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# -eq 0 ]] || { echo 'usage: publish-site.sh' >&2; exit 2; }
# wrangler uploads the directory whole, working tree and all, so what is deployed must be what is
# committed. This is also what keeps a lake out: site/ was the lake's staging directory before
# lake-site/, and a catalog.duckdb or duckdata/ built into it (dd-flock build --out site) is
# untracked now, not ignored.
[[ -z "$(git status --porcelain --ignored -- site)" ]] ||
  { echo 'site/ differs from HEAD: commit or remove what git status --ignored shows' >&2
    exit 1; }
for file in index.html 404.html _headers; do
  [[ -f "site/$file" ]] || { echo "site/$file is missing" >&2; exit 1; }
done
# Checked here as well as in the justfile: without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy site \
  --project-name=duckdata-site \
  --branch=main \
  --commit-dirty=true
