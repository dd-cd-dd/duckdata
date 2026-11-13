#!/usr/bin/env bash
# Publish site/ and the dd_flock lake to the duckdata Pages project as a production deployment.
# `dd-flock build` stages the lake's live data files into site/duckdata (hardlinks, so no extra
# disk) beside a catalog whose data path is https://mallard.fish/duckdata/. wrangler hashes every
# file and uploads only those Cloudflare lacks, so an update sends just the new parquet files and
# catalog. Every deployment is a full manifest, which is why all of the lake is staged each time.
# Pass --verify to then hash the whole published lake against the local one (downloads ~14 GB).
# Requires CLOUDFLARE_API_TOKEN (exported from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
uv run dd-flock build https://mallard.fish/duckdata/ --out site
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy site \
  --project-name=duckdata \
  --branch=main \
  --commit-dirty=true
if [[ "${1:-}" == "--verify" ]]; then
  uv run dd-flock verify ducklake:https://mallard.fish/catalog.duckdb
fi
