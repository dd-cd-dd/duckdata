#!/usr/bin/env bash
# Publish the docs site to the duckdata-docs Pages project (production, https://docs.mallard.fish):
# apps/dd-docs renders docs/ with Astro and indexes it with Pagefind, docs/README.md as the index.
set -euo pipefail
cd "$(dirname "$0")/.."
# Without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
dist=apps/dd-docs/dist
pnpm install --frozen-lockfile
pnpm exec vp run dd-docs#build
# 404.html is load-bearing: without it Pages answers a missing path with index.html and a 200.
[[ -f "$dist/404.html" ]] || { echo "$dist/404.html is missing" >&2; exit 1; }
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy "$dist" \
  --project-name=duckdata-docs \
  --branch=main \
  --commit-dirty=true
