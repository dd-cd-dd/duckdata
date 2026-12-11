#!/usr/bin/env bash
# Publish the JupyterLite site to the duckdata-notebook Pages project (production,
# https://notebook.mallard.fish); with --build-only, stop once notebook-site/ is built and checked.
# jupyterlite/ is the lite dir: jupyter_lite_config.json configures the build, jupyter-lite.json
# the page, overrides.json the settings; notebooks/ becomes the site's files. Pyodide and nearly
# all its packages are not in the site: the kernel loads them from jsDelivr. ddb-notebook-host is:
# built here into dist/ddb-notebook-host, it goes with the kernel's own few pure-Python wheels into
# static/pyodide-lock/, where the config's PyodideLockAddon writes the site's pyodide-lock.json,
# so a notebook imports it with no %pip. So is the kernel's duckdb, which this does not build:
# packages/duckdb_pyodide/build.sh leaves it in dist/duckdb-pyodide (about 5 minutes), and the lock
# then gives `import duckdb` that wheel instead of Pyodide's 1.5.1, which cannot read the lake.
# The lake is not part of this site: a notebook reads it cross-origin from https://lake.mallard.fish
# (the duckdata-lake project, scripts/publish-lake.sh), so this needs neither it nor Postgres.
# A build is incremental and never deletes, so each one starts from nothing.
# A visitor's saved copy of a notebook lives in their browser and shadows the published one from
# then on. overrides.json turns autosave off, which made such a copy two minutes after a cell ran,
# so only an explicit save does; a new contentsStorageName in jupyter-lite.json shows every visitor
# the published files again and makes everything they saved or created unreachable (it stays in
# the old IndexedDB database, which no UI reads).
# jupyterlite/404.html is load-bearing: without it Pages answers a missing path with index.html
# and a 200. jupyterlite/index.html replaces the root page, which can only open the Launcher, with
# one that opens welcome.ipynb. Deploying requires CLOUDFLARE_API_TOKEN (from ~/.bashrc).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# -eq 0 || ( $# -eq 1 && $1 == --build-only ) ]] ||
  { echo 'usage: publish-notebooks.sh [--build-only]' >&2; exit 2; }
# notebooks/ is published whole, working tree and all: measured, an untracked data.csv, README.md
# and sub/inner.ipynb all reached files/ at exit 0. So what is deployed must be what is committed.
[[ "${1:-}" == --build-only || -z "$(git status --porcelain --ignored -- notebooks)" ]] ||
  { echo 'notebooks/ differs from HEAD: commit or remove what git status --ignored shows' >&2
    exit 1; }
unset UV_ENV_FILE # nothing here reads .env; exported, it fails `uv run` where there is no .env
compgen -G 'dist/duckdb-pyodide/duckdb-*.whl' >/dev/null ||
  { echo 'no wheel in dist/duckdb-pyodide: run packages/duckdb_pyodide/build.sh' >&2; exit 1; }
rm -rf notebook-site jupyterlite/.cache .jupyterlite.doit.db dist/ddb-notebook-host
uv build --quiet --package ddb-notebook-host --wheel --out-dir dist/ddb-notebook-host
# By default jupyter_lite_config.json is also read from the cwd and the Jupyter config dirs
# (~/.jupyter, ...): `apps: ["lab"]` in either built 471 files, exit 0. The last flag stops that.
uv run jupyter lite build --lite-dir jupyterlite --output-dir notebook-site \
  --LiteBuildApp.config_file_paths=jupyterlite
cp jupyterlite/404.html jupyterlite/index.html notebook-site/
# The build fails open, each measured at exit 0: an unparsable jupyter_lite_config.json or
# jupyter-lite.json is skipped, a mistyped key is a warning, a missing overrides.json is nothing
# and so is a mistyped plugin id in it: autosave is read on the line after the right id. A wheel
# the lock addon cannot find is a warning, and the lock is then written without it.
{ [[ -z "$(find notebook-site -name '*.map' -print -quit)" ]] &&
  grep -q '"ddb-notebook-host"' notebook-site/static/pyodide-lock/pyodide-lock.json &&
  grep -q contentsStorageName notebook-site/jupyter-lite.json &&
  grep -A1 -F '"@jupyterlab/docmanager-extension:plugin": {' notebook-site/jupyter-lite.json |
    grep -q '"autosave": false'; } ||
  { echo 'jupyterlite/*.json not in the build: sourcemaps, lock, storage name or autosave' >&2
    exit 1; }
# The lock's duckdb must be the site's own wheel (Pyodide's is a bare file name, on jsDelivr), of
# the DuckDB the lake is written with (the workspace's), and bring tzdata.
uv run python - <<'EOF' ||
import json
import pathlib

import duckdb

lock = json.loads(pathlib.Path("notebook-site/static/pyodide-lock/pyodide-lock.json").read_text())
entry = lock["packages"]["duckdb"]
raise SystemExit(
    entry["version"] != duckdb.__version__
    or "static/pyodide-lock/" not in entry["file_name"]
    or "tzdata" not in entry["depends"]
)
EOF
  { echo "the lock's duckdb is not dist/duckdb-pyodide's wheel at the workspace's version" >&2
    exit 1; }
# In files/ but not in all.json, a notebook is listed nowhere and Lab says it does not exist.
# Names must be ASCII: all.json escapes anything else, so café.ipynb is reported missing.
for notebook in notebooks/*.ipynb; do
  { cmp -s "$notebook" "notebook-site/files/${notebook##*/}" &&
    grep -qF "\"path\": \"${notebook##*/}\"" notebook-site/api/contents/all.json; } ||
    { echo "$notebook did not reach the build" >&2; exit 1; }
done
[[ -f notebook-site/files/welcome.ipynb ]] ||
  { echo 'jupyterlite/index.html opens welcome.ipynb, which is not in the build' >&2; exit 1; }
# The Pages limits: 25 MiB a file, 20,000 files a deployment.
oversized=$(find notebook-site -type f -size +26214400c)
[[ -z "$oversized" ]] || { printf 'over 25 MiB:\n%s\n' "$oversized" >&2; exit 1; }
files=$(find notebook-site -type f | wc -l)
(( files <= 20000 )) || { echo "$files files: over 20,000" >&2; exit 1; }
bytes=$(find notebook-site -type f -printf '%s\n' | awk '{b += $1} END {print b}')
echo "notebook-site: $files files, $bytes bytes"
[[ "${1:-}" != --build-only ]] || exit 0
# Checked here as well as in the justfile: without it wrangler would use a stored OAuth login.
: "${CLOUDFLARE_API_TOKEN:?publishing needs CLOUDFLARE_API_TOKEN}"
CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 \
  npx --yes wrangler@4.154.0 pages deploy notebook-site \
  --project-name=duckdata-notebook \
  --branch=main \
  --commit-dirty=true
