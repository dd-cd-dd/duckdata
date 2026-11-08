#!/usr/bin/env bash
# Publish site/ to the duckdata Pages project as a production deployment.
# Requires CLOUDFLARE_API_TOKEN (exported from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy site \
  --project-name=duckdata \
  --branch=main \
  --commit-dirty=true
