#!/usr/bin/env bash
# Publish the lake console and the lake to the duckdata Pages project (production,
# https://mallard.fish). The console (packages/dd_console) is built into site/index.html and
# site/assets/, so it reads the lake beside it, same-origin. Needs node >= 24 and pnpm.
# `dd-flock build` writes site/catalog.duckdb and hardlinks the live parquet into site/duckdata/.
# Every deployment is a full manifest, so the whole lake is staged, but wrangler uploads only the
# files Cloudflare lacks (by content hash). --verify then compares the published lake with the
# local one, table by table (downloads ~14 GB). Requires CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_ENV_FILE=.env # the lake catalog's Postgres connection (PG*)
pnpm --dir packages/dd_console install --frozen-lockfile
pnpm --dir packages/dd_console build
rm -rf site/assets
cp -r packages/dd_console/dist/. site/
uv run dd-flock build https://mallard.fish/duckdata/ --out site
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy site \
  --project-name=duckdata \
  --branch=main \
  --commit-dirty=true
if [[ "${1:-}" == "--verify" ]]; then
  uv run dd-flock verify ducklake:https://mallard.fish/catalog.duckdb
fi
