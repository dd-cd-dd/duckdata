#!/usr/bin/env bash
# Publish the chart dashboards to the duckdata-chart Pages project (production,
# https://chart.mallard.fish). apps/dd-chart is a static, hash-routed page; the dashboards read the
# lake cross-origin from https://lake.mallard.fish/ (CORS is on the whole host), so this needs
# neither the lake nor Postgres. Needs node >= 24.11 and pnpm, and CLOUDFLARE_API_TOKEN.
set -euo pipefail
cd "$(dirname "$0")/.."
# Without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
dist=apps/dd-chart/dist
pnpm install --frozen-lockfile
# vp build empties dist/ first; public/ (_headers, 404.html) is copied in, so dist/ is the whole deployment.
pnpm exec vp run dd-chart#build
# 404.html is load-bearing: without it Pages answers a missing path with index.html and a 200.
[[ -f "$dist/404.html" ]] || { echo "$dist/404.html is missing" >&2; exit 1; }
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy "$dist" \
  --project-name=duckdata-chart \
  --branch=main \
  --commit-dirty=true
