# Every recipe runs from the repo root whatever the cwd, which the lake needs: duckdata/, .cache/
# and incubator/ are all cwd-relative. `.env` (cp .env.example .env) holds the catalog's
# PGSERVICEFILE and PGSERVICE, FRED_API_KEY and CLOUDFLARE_ACCOUNT_ID; just exports it to every
# recipe, which a bare `uv run` does not (that needs `--env-file .env` or
# `export UV_ENV_FILE=.env`). Each JS app's own tasks (dev, build, test, e2e, deploy) are scripts
# of its package.json: `pnpm exec vp run <app>#<script>`.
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
[doc('Scrape into lake.raw: just scrape <--from-scratch|--if-changed> SOURCE [DATASET [SUBSET...]]; uv run dd-scrape --help lists the sources')]
[group('lake')]
scrape mode source *args:
    if [[ "${3:--}" == -* ]]; then uv run dd-scrape "$2" scrape "$1" "${@:3}"; else uv run dd-scrape "$2" "$3" scrape "$1" "${@:4}"; fi

[doc('Download a dataset to .cache and land nothing; arguments as for scrape, but a DATASET is needed')]
[group('lake')]
download mode source dataset *args:
    uv run dd-scrape "$2" "$3" download "$1" "${@:4}"

[doc('Build lake.data from lake.raw: just build SOURCE [DATASET or TABLE...], as just build bls ces')]
[group('lake')]
build source *tables:
    uv run dd-clean "$1" build "${@:2}"

[doc('Download the lake files this machine lacks: just pull <raw|clean> SOURCE [DATASET]')]
[group('lake')]
pull layer source dataset="":
    uv run dd-scrape "$2" ${3:+"$3"} pull "$1"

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

# Production: one Pages project and host per site (infra/cf.tf), deployed by wrangler (the lake by
# dd-flock) with the CLOUDFLARE_ACCOUNT_ID of .env and a CLOUDFLARE_API_TOKEN. The lake goes first, as the console
# reads it; the charts deploy alone (`pnpm exec vp run dd-chart#deploy`). After a failure, rerun
# the failed site's own step.
[doc('Deploy the lake, the landing page, the console and the docs (Cloudflare Pages); --verify diffs the published lake against the local one')]
[group('publish')]
publish *args: (publish-lake args)
    pnpm exec wrangler pages deploy site --project-name=duckdata-site --branch=main --commit-dirty=true
    pnpm exec vp run dd-console#deploy
    pnpm exec vp run dd-docs#deploy

# Only the files written since the last publish are read and uploaded, so the whole lake need not be
# on this machine (docs/dev/lake-patterns.md). What was sent stays up, so after a failure rerun the recipe.
[doc('Upload the lake files written since the last publish and deploy the catalog to https://lake.mallard.fish (Cloudflare Pages); --verify then diffs the published lake against the local one')]
[group('publish')]
publish-lake *args:
    #!/usr/bin/env bash
    set -euo pipefail
    case "$*" in ""|--verify) ;; *) echo "publish-lake takes only --verify; for a preview see dd-flock publish --help" >&2; exit 2 ;; esac
    : "${CLOUDFLARE_ACCOUNT_ID:?needed to publish, in .env}"
    : "${CLOUDFLARE_API_TOKEN:?needed to publish, in .env or the shell}"
    uv run dd-flock publish
    if [[ "${1:-}" == --verify ]]; then uv run dd-flock verify; fi
