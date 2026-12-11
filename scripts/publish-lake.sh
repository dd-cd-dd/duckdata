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
# (the lake's catalog; `just publish-lake` starts it), CLOUDFLARE_API_TOKEN (from ~/.bashrc), curl
# and jq.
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
# Upload first, in batches, then deploy: one `wrangler pages deploy` cannot upload a large lake.
# Its upload token lasts 30 minutes; the uploads in flight when it expires fail after another has
# renewed it, and each is counted against a budget of five retries that every upload shares and
# nothing resets, so the run dies with "Expired JWT" at about the third expiry. And it registers
# what it uploaded only once everything is up, so the next run starts again from nothing.
# Measured: the first upload of this lake (45.7 GB) stopped 94 minutes in, 1,688 of 3,743 files
# and 31.4 GB up (5.8 MB/s), and the rerun began at 0.
# `wrangler pages project upload` (the upload half of a deploy, absent from wrangler's help)
# uploads the files of a directory that Cloudflare lacks and registers them, with no deployment:
# a batch that is up stays up, and a rerun of this script resumes at the first batch that is not.
# Each batch (2 GiB: 6 minutes at that rate) gets a token of its own, which that command cannot
# renew: its code retries an expired one for ever, hence the timeout. The deploy then finds every
# file present and sends none. When nothing is new this costs a second hashing of the lake
# (4 minutes for 45.7 GB).
account=10268f9d5bc93c824a03ccf8f7be6595
stage=$PWD/.tmp/lake-upload # hardlinks, so on the lake's filesystem
trap 'rm -rf "$stage" "$stage.batches"' EXIT
mkdir -p "$stage"
find lake-site -type f ! -name _headers -printf '%s\t%P\n' | sort -t $'\t' -k 2 |
  awk -F '\t' -v OFS='\t' 'BEGIN {batch = 1}
    size > 0 && size + $1 > 2147483648 {batch++; size = 0}
    {size += $1; print batch, $2}' > "$stage.batches"
batches=$(tail -n 1 "$stage.batches" | cut -f 1)
for ((batch = 1; batch <= batches; batch++)); do
  rm -rf "$stage"
  mkdir "$stage"
  awk -F '\t' -v batch="$batch" '$1 == batch {print $2}' "$stage.batches" |
    (cd lake-site && xargs -d '\n' cp -l --parents -t "$stage")
  echo "batch $batch of $batches: $(find "$stage" -type f | wc -l) files"
  attempt=1
  until jwt=$(curl -fsS -H @<(printf 'Authorization: Bearer %s' "$CLOUDFLARE_API_TOKEN") \
      "https://api.cloudflare.com/client/v4/accounts/$account/pages/projects/duckdata-lake/upload-token" |
      jq -er .result.jwt) &&
    CF_PAGES_UPLOAD_JWT=$jwt timeout 29m \
      npx --yes wrangler@4.154.0 pages project upload "$stage"; do
    (( attempt < 3 )) || { echo "batch $batch failed $attempt times: giving up" >&2; exit 1; }
    attempt=$((attempt + 1))
    echo "batch $batch failed: uploading it again (attempt $attempt of 3)" >&2
  done
done
CLOUDFLARE_ACCOUNT_ID=$account \
  npx --yes wrangler@4.154.0 pages deploy lake-site \
  --project-name=duckdata-lake \
  --branch=main \
  --commit-dirty=true
if [[ "${1:-}" == --verify ]]; then
  uv run dd-flock verify ducklake:https://lake.mallard.fish/catalog.duckdb
fi
