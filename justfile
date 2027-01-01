# Every recipe runs from the repo root whatever the cwd, which the lake needs: duckdata/, .cache/
# and incubator/ are all cwd-relative. `.env` (cp .env.example .env) holds the catalog's
# PGSERVICEFILE and PGSERVICE, FRED_API_KEY and CLOUDFLARE_ACCOUNT_ID; just exports it to every
# recipe, which a bare `uv run` does not (that needs `--env-file .env` or
# `export UV_ENV_FILE=.env`). Each JS app's own tasks (dev, build, test, e2e) are scripts of its
# package.json: `pnpm exec vp run <app>#<script>`.
set dotenv-load
set positional-arguments
set shell := ["bash", "-euo", "pipefail", "-c"]

_default:
    @"{{ just_executable() }}" --list --justfile "{{ justfile() }}"

# `incubate init` is idempotent (egg.sql is all IF NOT EXISTS), so it is safe on an existing lake.
[doc('Hatch the lake if new, then apply pending incubator/V*.sql; run alone: it locks duckdata/incubator.duckdb')]
[group('lake')]
migrate:
    uv run incubate init
    uv run incubate migrate

# A failure leaves whole landings and tables: scrape prints the command for what is left, a build is
# run again. One writer per dataset; different datasets may run side by side
# (docs/dev/scrape-and-build-runbook.md).
[doc('Scrape into lake.raw: just scrape <--from-scratch|--if-changed> SOURCE [DATASET [SUBSET...]]; --help lists the datasets')]
[group('lake')]
scrape *args:
    uv run dd-scrape scrape "$@"

[doc('Build lake.data from lake.raw: just build SOURCE [DATASET or TABLE...], as just build bls ces')]
[group('lake')]
build source *tables:
    uv run dd-clean "$1" build "${@:2}"

[doc('Download the lake files this machine lacks: just pull <raw|clean> SOURCE [DATASET]')]
[group('lake')]
pull *args:
    uv run dd-scrape pull "$@"

[doc('Hatch and migrate the lake, then scrape and build OEWS, CES and SAE')]
[group('lake')]
seed: migrate (scrape "--if-changed" "bls" "oews") (scrape "--if-changed" "bls" "ces") (scrape "--if-changed" "bls" "sae") (build "bls" "oews" "ces" "sae")

# Wipes ~30 GB of downloads and the whole lake: the catalog first (every table of the Neon catalog
# database, its public schema dropped and made again), so a failure leaves the files it names.
# Afterwards the lake is empty but migrated.
[confirm("Drop every table of the Neon catalog and delete .cache/ (every download) and duckdata/ (the lake's files and migration state)? [y/N]")]
[doc('Wipe the catalog, the download cache and the lake, then hatch an empty migrated lake')]
[group('lake')]
clean-slate: && migrate
    uv run python -c "import duckdb; con = duckdb.connect(); con.execute(\"attach '' as catalog (type postgres)\"); [con.execute('call postgres_execute(?, ?)', ['catalog', sql]) for sql in ['drop schema public cascade', 'create schema public']]"
    rm -rf .cache/ duckdata/

# The catalog stores the data path as duckdata/, relative, so this only finds the parquet from the
# repo root. Writing here while a scrape or a build runs conflicts with it; extra args go to harlequin.
[doc('Browse and query the lake in harlequin')]
[group('lake')]
harlequin *args:
    uv run harlequin -a duckdb ducklake:postgres: "$@"

# Read-only and needs no Postgres. Runs every checker and reports all failures, not just the first.
[doc('Typecheck, format-check and lint Python, SQL and the JS apps without changing a tracked file')]
[group('dev')]
check:
    #!/usr/bin/env bash
    set -uo pipefail
    failed=()
    uv run pyrefly check || failed+=(pyrefly)
    uv run ruff format --check || failed+=('ruff format')
    uv run ruff check || failed+=('ruff check')
    uv run sqlfluff lint . || failed+=(sqlfluff)
    pnpm exec vp run -r check || failed+=(apps)
    if (( ${#failed[@]} )); then
      printf 'failed: %s\n' "${failed[*]}" >&2
      echo 'just fix applies what can be fixed automatically' >&2
      exit 1
    fi

# ruff's fixes go first (pyproject.toml enables its unsafe fixes) and the formatter after, as fixes
# can leave code unformatted. Fixers only report what they cannot fix: `check` then lists it.
[doc('Apply every automatic fix (ruff, sqlfluff, eslint, oxfmt), then check what is left')]
[group('dev')]
fix: && check
    -uv run ruff check --fix --quiet
    uv run ruff format
    -uv run sqlfluff fix . --quiet
    -pnpm exec vp run -r fix

# A test that needs a lake gets a database of its own on a throwaway Postgres container that the
# tests start themselves (conftest.py, testcontainers): Docker must be up, and no test reaches the
# Neon catalog or the developer's lake whatever PG* .env loads.
[doc("Run pytest with any pytest args (just test -q packages/dd_clean -k ces); with none, the JS apps' unit tests too")]
[group('dev')]
test *args:
    #!/usr/bin/env bash
    set -euo pipefail
    uv run pytest "$@"
    if (( $# == 0 )); then
      pnpm exec vp run -r test
    fi

# About 5 s more a small transaction, 40 s for one of 80 MB in 77 files: an hour and a half for a build of all QCEW's 1,092 periods.
[doc('Run a recipe with each lake transaction staged on Cloudflare before it commits, so any machine can publish it: just staged scrape --from-scratch bls ces')]
[group('publish')]
staged +recipe:
    : "${CLOUDFLARE_ACCOUNT_ID:?needed to stage, in .env}"
    : "${CLOUDFLARE_API_TOKEN:?needed to stage, in .env or the shell}"
    DD_FLOCK_STAGE_PROJECT=duckdata-lake "{{ just_executable() }}" "$@"

# Production: one Pages project and host per site (infra/cf.tf), each deployed by `deploy`. The lake
# goes first, as the console reads it; the charts, the notebook and the MCP site deploy alone
# (`just deploy chart`). After a failure, rerun the failed site's own `just deploy`.
[doc('Deploy the lake, the landing page, the console and the docs (Cloudflare Pages); --verify diffs the published lake against the local one')]
[group('publish')]
publish *args: (publish-lake args) (deploy "site") (deploy "console") (deploy "docs")

# What CI runs for a pushed tag pages-PAGE (.github/workflows/pages.yml), and the same by hand:
# build the site, then upload it with wrangler to its project's production branch, with the
# CLOUDFLARE_ACCOUNT_ID of .env and a CLOUDFLARE_API_TOKEN. The lake is `publish-lake`, which needs
# the catalog. The notebook's duckdb wheel is built unless the one here was built from the same
# packages/duckdb_pyodide; its site build exits 0 without the wheel and locks Pyodide's own, which
# cannot read the lake, so the lock is checked. Of apps/dd-mcp's build only the files the sidebar
# fetches are deployed: all of dist/ would put the old connectors' function back (infra/README.md).
[doc('Build and deploy one site to Cloudflare Pages: just deploy <site|lake|console|chart|docs|notebook|mcp>')]
[group('publish')]
deploy page:
    #!/usr/bin/env bash
    set -euo pipefail
    : "${CLOUDFLARE_ACCOUNT_ID:?needed to deploy, in .env}"
    : "${CLOUDFLARE_API_TOKEN:?needed to deploy, in .env or the shell}"
    case "$1" in
      site)
        dir=site ;;
      lake)
        exec "{{ just_executable() }}" publish-lake ;;
      console)
        VITE_LAKE_URL=https://lake.mallard.fish/ pnpm exec vp run dd-console#build
        dir=apps/dd-console/dist ;;
      chart|docs)
        pnpm exec vp run "dd-$1#build"
        dir="apps/dd-$1/dist" ;;
      notebook)
        [[ $(cat dist/duckdb-pyodide/inputs 2>/dev/null) == "$(cat packages/duckdb_pyodide/build.sh packages/duckdb_pyodide/http_client_xhr.inc | sha256sum)" ]] ||
          packages/duckdb_pyodide/build.sh
        rm -rf notebook-site apps/jupyterlite/.cache .jupyterlite.doit.db
        uv run jupyter lite build --lite-dir apps/jupyterlite --output-dir notebook-site --LiteBuildApp.config_file_paths=apps/jupyterlite
        cp apps/jupyterlite/404.html apps/jupyterlite/index.html notebook-site/
        jq -e --arg version "$(uv run python -c 'import duckdb; print(duckdb.__version__)')" \
          '.packages.duckdb | .version == $version and (.file_name | contains("static/pyodide-lock/")) and (.depends | index("tzdata") != null)' \
          notebook-site/static/pyodide-lock/pyodide-lock.json >/dev/null ||
          { echo "notebook-site locks a duckdb that is not dist/duckdb-pyodide's wheel at the workspace's version" >&2; exit 1; }
        dir=notebook-site ;;
      mcp)
        pnpm exec vp run dd-mcp#build
        dir=.tmp/mcp-site
        rm -rf "$dir"
        mkdir -p "$dir"
        cp -r apps/dd-mcp/dist/duckdb apps/dd-mcp/dist/kb apps/dd-mcp/dist/404.html apps/dd-mcp/dist/_headers "$dir/" ;;
      *)
        echo "no site $1: site, lake, console, chart, docs, notebook or mcp" >&2
        exit 2 ;;
    esac
    pnpm exec wrangler pages deploy "$dir" --project-name="duckdata-$1" --branch=main --commit-dirty=true

# Only the files written since the last publish are read and uploaded, so the whole lake need not be
# on this machine (docs/dev/lake-patterns.md). What was sent stays up, so after a failure rerun the recipe.
# --without leaves a table out of this publish; dd_flock.lakes.UNPUBLISHED lists those left out of every
# one. --dry-run writes the catalog and the manifest, checks them and sends nothing.
[doc('Upload the lake files written since the last publish and deploy the catalog to https://lake.mallard.fish (Cloudflare Pages); --verify then diffs the published lake against the local one; --without=TABLE leaves a table out; --dry-run only counts')]
[group('publish')]
publish-lake *args:
    #!/usr/bin/env bash
    set -euo pipefail
    verify= dry= without=()
    for arg in $*; do  # publish passes them on as one word
      case "$arg" in
        --verify) verify=1 ;;
        --without=*) without+=("$arg") ;;
        --dry-run) dry=1 ;;
        *) echo "publish-lake takes --verify, --without=TABLE and --dry-run; for a preview see dd-flock publish --help" >&2; exit 2 ;;
      esac
    done
    if [[ -n $dry ]]; then exec uv run dd-flock publish --dry-run "${without[@]}"; fi
    : "${CLOUDFLARE_ACCOUNT_ID:?needed to publish, in .env}"
    : "${CLOUDFLARE_API_TOKEN:?needed to publish, in .env or the shell}"
    uv run dd-flock publish "${without[@]}"
    if [[ -n $verify ]]; then uv run dd-flock verify "${without[@]}"; fi
