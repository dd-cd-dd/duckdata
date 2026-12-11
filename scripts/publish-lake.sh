#!/usr/bin/env bash
# Publish the lake to the duckdata-lake Pages project (production, https://lake.mallard.fish),
# where a DuckDB 2.0.1 or newer attaches it as ducklake:https://lake.mallard.fish/catalog.duckdb
# and the console (console.mallard.fish) and the notebooks (notebook.mallard.fish) read it
# cross-origin.
# `dd-flock build` writes lake-site/catalog.duckdb, whose data path is the absolute URL given
# here, and hardlinks the live parquet into lake-site/duckdata/ (so lake-site/ must be on the
# lake's filesystem). lake-site/_headers and lake-site/404.html are committed; the rest is not.
# Every deployment is a full manifest, so the whole lake is staged, but wrangler uploads only the
# files Cloudflare lacks (by content hash). --verify then compares the published lake with the
# local one, table by table, which downloads the whole published lake. Needs the compose Postgres
# (the lake's catalog; `just publish-lake` starts it) and CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# -eq 0 || ( $# -eq 1 && $1 == --verify ) ]] ||
  { echo 'usage: publish-lake.sh [--verify]' >&2; exit 2; }
# Before the build, not after it: without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
export UV_ENV_FILE=.env # the lake catalog's Postgres connection (PG*)
uv run dd-flock build https://lake.mallard.fish/duckdata/ --out lake-site
# The build owns catalog.duckdb and duckdata/ and removes links that are no longer live; anything
# else beside the two committed files would be published with them.
strays=$(find lake-site -mindepth 1 -maxdepth 1 \
  ! -name _headers ! -name 404.html ! -name catalog.duckdb ! -name duckdata)
[[ -z "$strays" ]] || { printf 'not part of the lake:\n%s\n' "$strays" >&2; exit 1; }
# Without _headers the data files are not immutable and the catalog is not no-cache; without
# 404.html a missing file is not a plain 404.
for file in _headers 404.html catalog.duckdb; do
  [[ -f "lake-site/$file" ]] || { echo "lake-site/$file is missing" >&2; exit 1; }
done
# The Pages limits: 25 MiB a file, 20,000 files a deployment. dd-flock refuses an oversized data
# file itself, but nothing else measures the catalog or counts the files.
oversized=$(find lake-site -type f -size +26214400c)
[[ -z "$oversized" ]] || { printf 'over 25 MiB:\n%s\n' "$oversized" >&2; exit 1; }
files=$(find lake-site -type f | wc -l)
(( files <= 20000 )) || { echo "$files files: over 20,000" >&2; exit 1; }
bytes=$(find lake-site -type f -printf '%s\n' | awk '{b += $1} END {print b}')
echo "lake-site: $files files, $bytes bytes"
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy lake-site \
  --project-name=duckdata-lake \
  --branch=main \
  --commit-dirty=true
if [[ "${1:-}" == --verify ]]; then
  uv run dd-flock verify ducklake:https://lake.mallard.fish/catalog.duckdb
fi
