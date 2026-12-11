#!/usr/bin/env bash
# Publish the lake console to the duckdata-console Pages project (production,
# https://console.mallard.fish). The console (packages/dd_console) is a static page; it reads the
# lake cross-origin from https://lake.mallard.fish/, a URL baked in at build time from
# VITE_LAKE_URL (unset, as in dev and the tests, the console reads the lake beside it; ?lake=
# overrides either). So this needs neither the lake nor Postgres, and never touches the lake's
# deployment. Needs node >= 24 and pnpm, and CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# -eq 0 ]] || { echo 'usage: publish-console.sh' >&2; exit 2; }
lake=https://lake.mallard.fish/
dist=packages/dd_console/dist
pnpm --dir packages/dd_console install --frozen-lockfile
# vite empties dist/ first, so nothing of an earlier build is deployed.
VITE_LAKE_URL=$lake pnpm --dir packages/dd_console build
# The build itself emits 404.html and _headers, copied from packages/dd_console/pages/
# (vite.config.ts). 404.html is load-bearing: without it Pages answers a missing path with
# index.html and a 200. _headers makes the content-hashed /assets/* immutable and has the page that
# names them revalidated on every visit, or a returning browser keeps an old console.
# The build fails open on each of these, so check what is about to be deployed. A build that
# ignored VITE_LAKE_URL would publish a console that looks for a lake on its own host, where
# there is none; vite inlines the variable, so the URL is in the bundle exactly when it was read.
for file in index.html 404.html _headers; do
  [[ -f "$dist/$file" ]] || { echo "$dist/$file is missing" >&2; exit 1; }
done
awk '$0 == "/assets/*" { rule = 1; next }
     /^[^ \t]/ { rule = 0 }
     rule && /Cache-Control:.*immutable/ { found = 1 }
     END { exit !found }' "$dist/_headers" ||
  { echo "$dist/_headers does not make /assets/* immutable" >&2; exit 1; }
grep -rqF "$lake" "$dist/assets" "$dist/index.html" ||
  { echo "the build does not name $lake: packages/dd_console ignored VITE_LAKE_URL" >&2
    exit 1; }
[[ ! -e $dist/catalog.duckdb && ! -e $dist/duckdata ]] ||
  { echo "$dist holds a lake: the console is deployed without one" >&2; exit 1; }
# The Pages limits: 25 MiB a file, 20,000 files a deployment.
oversized=$(find "$dist" -type f -size +26214400c)
[[ -z "$oversized" ]] || { printf 'over 25 MiB:\n%s\n' "$oversized" >&2; exit 1; }
files=$(find "$dist" -type f | wc -l)
(( files <= 20000 )) || { echo "$files files: over 20,000" >&2; exit 1; }
echo "$dist: $files files"
# Checked here as well as in the justfile: without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy "$dist" \
  --project-name=duckdata-console \
  --branch=main \
  --commit-dirty=true
