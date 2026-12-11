#!/usr/bin/env bash
# Build apps/dd-chart and deploy dist/ (public/ supplies _headers and 404.html) to the duckdata-chart
# Pages project, https://chart.mallard.fish. Needs node >= 24.11, pnpm and CLOUDFLARE_API_TOKEN.
set -euo pipefail
cd "$(dirname "$0")/.."
# Without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
pnpm install --frozen-lockfile
pnpm exec vp run dd-chart#build
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy apps/dd-chart/dist \
  --project-name=duckdata-chart \
  --branch=main \
  --commit-dirty=true
