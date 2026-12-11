#!/usr/bin/env bash
# Publish the docs site to the duckdata-docs Pages project (production, https://docs.mallard.fish).
# apps/dd-docs renders docs/ with Astro, docs/README.md as the index. A static site that reads
# nothing at runtime, so this needs neither the lake nor Postgres. Needs node >= 24.11 and pnpm,
# and CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# -eq 0 ]] || { echo 'usage: publish-docs.sh' >&2; exit 2; }
dist=apps/dd-docs/dist
pnpm install --frozen-lockfile
# astro build empties dist/ first, so nothing of an earlier build is deployed.
pnpm exec vp run dd-docs#build
# 404.html is load-bearing: without it Pages answers a missing path with index.html and a 200.
# _headers has the pages revalidated on every visit, or a returning browser keeps old docs.
for file in index.html 404.html _headers; do
  [[ -f "$dist/$file" ]] || { echo "$dist/$file is missing" >&2; exit 1; }
done
# The index must be docs/README.md, whose table is the only doc that links Narwhals' site.
grep -qF 'https://narwhals-dev.github.io/narwhals/' "$dist/index.html" ||
  { echo "$dist/index.html is not docs/README.md" >&2; exit 1; }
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
  --project-name=duckdata-docs \
  --branch=main \
  --commit-dirty=true
