#!/usr/bin/env bash
# Publish the lake console to the duckdata-console Pages project (production,
# https://console.mallard.fish). The console (apps/dd-console) is a static page; it reads the
# lake cross-origin from https://lake.mallard.fish/, a URL baked in at build time from
# VITE_LAKE_URL (unset, as in dev and the tests, the console reads the lake beside it; ?lake=
# overrides either). So this needs neither the lake nor Postgres, and never touches the lake's
# deployment. Needs node >= 24.11 and pnpm, and CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
lake=https://lake.mallard.fish/
dist=apps/dd-console/dist
pnpm install --frozen-lockfile
# vp build empties dist/ first, so nothing of an earlier build is deployed. It also emits _headers
# and 404.html from apps/dd-console/pages/ (vite.config.ts), so dist/ is the whole deployment.
VITE_LAKE_URL=$lake pnpm exec vp run dd-console#build
# A build that ignored VITE_LAKE_URL would still pass, then publish a console that looks for a lake
# on its own host, where there is none. Vite inlines the variable, so the URL is in the bundle
# exactly when it was read.
grep -rqF "$lake" "$dist/assets" ||
  { echo "the build does not name $lake: apps/dd-console ignored VITE_LAKE_URL" >&2; exit 1; }
# Checked here as well as in the justfile: without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy "$dist" \
  --project-name=duckdata-console \
  --branch=main \
  --commit-dirty=true
