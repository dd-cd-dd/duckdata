# Every recipe runs from the repo root whatever the cwd, which the lake needs: duckdata/, .cache/
# and incubator/ are all cwd-relative. `.env` (cp .env.example .env) holds the catalog's
# PGSERVICEFILE and PGSERVICE, FRED_API_KEY and CLOUDFLARE_ACCOUNT_ID; just exports it to every
# recipe, which a bare `uv run` does not (that needs `--env-file .env` or
# `export UV_ENV_FILE=.env`). Each JS app's own tasks (dev, build, test, e2e, deploy) are scripts
# of its package.json: `pnpm exec vp run <app>#<script>`.
set dotenv-load
set positional-arguments
set shell := ["bash", "-euo", "pipefail", "-c"]

# The lake.data tables each dataset's clean build writes (`dd-clean bls build --help` lists them),
# all of a dataset in one dd-clean process: two writers of one table conflict.
oews_tables := "oews.national_occupation oews.national_industry oews.national_ownership oews.state oews.metro oews.metro_division oews.nonmetro oews.series"
ces_tables := "ces.monthly ces.annual ces.diffusion ces.collection_rates"
sae_tables := "sae.state_monthly sae.state_annual sae.metro_monthly sae.metro_annual sae.metro_division_monthly sae.metro_division_annual sae.new_york_city_monthly sae.new_york_city_annual sae.diffusion_index"
qcew_tables := "qcew.national_quarterly qcew.state_quarterly qcew.county_quarterly qcew.msa_quarterly qcew.microsa_quarterly qcew.csa_quarterly qcew.national_annual qcew.state_annual qcew.county_annual qcew.msa_annual qcew.microsa_annual qcew.csa_annual"
fred_tables := "series.observations series.series series._releases series._catalog series._categories series._sources series._fred_tags"
hmda_tables := "hmda.filers hmda.loans hmda.applicants hmda.underwriting hmda.repayment_terms hmda.origination_fees hmda.subject_properties hmda.census_tracts"

_default:
    @"{{ just_executable() }}" --list --justfile "{{ justfile() }}"

# `incubate init` is idempotent (egg.sql is all IF NOT EXISTS), so it is safe on an existing lake.
[doc('Hatch the lake if new, then apply pending incubator/V*.sql; run alone: it locks duckdata/incubator.duckdb')]
[group('lake')]
migrate:
    uv run incubate init
    uv run incubate migrate

# Needs a migrated lake (`just migrate`), which this does not run itself: incubate locks
# duckdata/incubator.duckdb, so parallel refreshes would fail on it. One writer process per table:
# never split a dataset across processes, but different datasets may run in parallel shells
# (`just refresh qcew` beside `just refresh hmda`). A dataset's build starts only after its own
# fetch exited 0. A failure stops the run and says how to retry: BLS and HMDA rerun the same
# refresh (a fetch downloads only uploads the lake lacks and deletes nothing, a build is
# idempotent), but a FRED fetch rerun starts over, so a dead FRED fetch continues with --resume,
# and a failed FRED build is rerun alone (the fetch landed). Stop on a 403. Never --force: it
# lands a second copy of an upload the lake holds. fred-series builds series.observations and the
# six metadata tables beside it; series, _catalog, _categories and _sources need fred-catalog landed once (and again for a series added since, or once a check
# names it): run `just refresh fred-catalog fred-series` the first time. fanniemae (Fannie Mae's loan performance
# files, raw only, opt-in: hours and ~100 GB) stops at its first failure, and after a 4xx must not
# be rerun until the cause is fixed. ukec-pef (the Electoral Commission's political finance
# database, raw only: about 10 min, 4 requests at a time) also stops at its first failure, and a dead
# run continues with --resume, which lands it once every file is held. rcl (the UK lobbying register,
# raw only: a half-hour crawl) stops at its first failure; unless a 403 or 429, continue it with
# --resume, which also lands a run that downloaded everything.
[doc('Fetch each dataset (oews ces sae qcew hmda fred-series fred-catalog fanniemae ukec-pef rcl) into lake.raw and build its lake.data tables (BLS, HMDA and FRED series; fred-series needs fred-catalog landed once; fanniemae, ukec-pef and rcl are raw only), in order')]
[group('lake')]
refresh +datasets:
    #!/usr/bin/env bash
    set -euo pipefail
    for dataset in "$@"; do
      case "$dataset" in
        oews|ces|sae|qcew|hmda|ukec-pef|rcl) ;;
        fred-series|fred-catalog) [[ -n "${FRED_API_KEY:-}" ]] || { echo "$dataset needs FRED_API_KEY in .env" >&2; exit 2; } ;;
        fanniemae) [[ -n "${FANNIE_MAE_CLIENT_ID:-}" && -n "${FANNIE_MAE_CLIENT_SECRET:-}" ]] || { echo "fanniemae needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET in .env" >&2; exit 2; } ;;
        *) echo "unknown dataset '$dataset': one of oews ces sae qcew hmda fred-series fred-catalog fanniemae ukec-pef rcl" >&2; exit 2 ;;
      esac
    done
    for dataset in "$@"; do
      step=fetch
      case "$dataset" in
        oews) uv run dd-scrape bls fetch --db oe && uv run dd-clean bls build {{ oews_tables }} ;;
        ces) uv run dd-scrape bls fetch --db ce && uv run dd-clean bls build {{ ces_tables }} ;;
        sae) uv run dd-scrape bls fetch --db sm && uv run dd-clean bls build {{ sae_tables }} ;;
        qcew) uv run dd-scrape bls fetch --db qcew && uv run dd-clean bls build {{ qcew_tables }} ;;
        hmda) uv run dd-scrape ffiec hmda fetch && uv run dd-clean ffiec build {{ hmda_tables }} ;;
        fred-series) uv run dd-scrape fred series fetch && step=build && uv run dd-clean fred build {{ fred_tables }} ;;
        fred-catalog) uv run dd-scrape fred catalog fetch ;;
        fanniemae) uv run dd-scrape fanniemae sflp fetch ;;
        ukec-pef) uv run dd-scrape ukec pef fetch ;;
        rcl) uv run dd-scrape orcl rcl fetch ;;
      esac || {
        status=$?
        case "$dataset:$step" in
          fred-series:build) echo "$dataset build failed (exit $status): its fetch landed; rerun" \
                    "uv run --env-file .env dd-clean fred build {{ fred_tables }}" \
                    "(after just refresh fred-catalog if a check named dd-scrape fred catalog fetch)" >&2 ;;
          fanniemae:*) echo "$dataset failed (exit $status): if it stopped on a 4xx (429/403/401, or the edge's 400)" \
                    "do not rerun until the cause is fixed; otherwise rerun just refresh fanniemae" >&2 ;;
          fred-*) echo "$dataset failed (exit $status): unless a 403, continue it with" \
                    "uv run --env-file .env dd-scrape fred ${dataset#fred-} fetch --resume" >&2 ;;
          ukec-pef:*) echo "$dataset failed (exit $status): unless a 403, continue it with" \
                    "uv run --env-file .env dd-scrape ukec pef fetch --resume" >&2 ;;
          rcl:*) echo "$dataset failed (exit $status): unless a 403 or 429, continue it with" \
                    "uv run --env-file .env dd-scrape orcl rcl fetch --resume" >&2 ;;
          *) echo "$dataset failed (exit $status): unless a 403, rerun just refresh $dataset" \
               "after 30 s, then 60 s, then 120 s" >&2 ;;
        esac
        [[ "$dataset" == "${@: -1}" ]] || echo "the datasets after $dataset did not run" >&2
        exit "$status"
      }
    done

# QCEW (~11 GB of zips) is opt-in: `just refresh qcew` once seeded.
[doc('Hatch and migrate the lake, then fetch and build the default datasets: OEWS, CES and SAE')]
[group('lake')]
seed: migrate (refresh "oews" "ces" "sae")

# Wipes ~30 GB of downloads and the whole lake: the catalog first (every table of the Neon catalog
# database, its public schema dropped and made again), so a failure leaves the files it names.
# Afterwards the lake is empty but migrated: refresh the datasets you need.
[confirm("Drop every table of the Neon catalog and delete .cache/ (every download) and duckdata/ (the lake's files and migration state)? [y/N]")]
[doc('Wipe the catalog, the download cache and the lake, then hatch an empty migrated lake')]
[group('lake')]
clean-slate: && migrate
    uv run python -c "import duckdb; con = duckdb.connect(); con.execute(\"attach '' as catalog (type postgres)\"); [con.execute('call postgres_execute(?, ?)', ['catalog', sql]) for sql in ['drop schema public cascade', 'create schema public']]"
    rm -rf .cache/ duckdata/

# The catalog stores the data path as duckdata/, relative, so this only finds the parquet from the
# repo root. Writing here while a refresh runs conflicts with it; extra args go to harlequin.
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

# Production: one Pages project and host per site (infra/cf.tf), deployed by wrangler with the
# CLOUDFLARE_ACCOUNT_ID of .env and a CLOUDFLARE_API_TOKEN. The lake goes first, as the console
# reads it; the charts deploy alone (`pnpm exec vp run dd-chart#deploy`). After a failure, rerun
# the failed site's own step.
[doc('Deploy the lake, the landing page, the console and the docs (Cloudflare Pages); --verify diffs the published lake against the local one')]
[group('publish')]
publish *args: (publish-lake args)
    pnpm exec wrangler pages deploy site --project-name=duckdata-site --branch=main --commit-dirty=true
    pnpm exec vp run dd-console#deploy
    pnpm exec vp run dd-docs#deploy

# wrangler uploads only the files Cloudflare lacks, but one `pages deploy` cannot upload a whole
# lake (docs/dev/lake-patterns.md), so upload in batches of at most 2 GiB first: each batch is a
# directory of hardlinks with an upload token of its own, and a rerun resumes at the first batch
# that is not up. The deploy then finds every file present.
[doc('Stage the local lake into apps/lake-site/ and deploy it to https://lake.mallard.fish (Cloudflare Pages); --verify then diffs the published lake against the local one')]
[group('publish')]
publish-lake *args:
    #!/usr/bin/env bash
    set -euo pipefail
    uv run dd-flock build https://lake.mallard.fish/duckdata/ --out apps/lake-site
    stage=$PWD/.tmp/lake-upload
    trap 'rm -rf "$stage" "$stage.batches"' EXIT
    mkdir -p .tmp
    find apps/lake-site -type f ! -name _headers -printf '%s\t%P\n' | sort -t $'\t' -k 2 |
      awk -F '\t' -v OFS='\t' 'BEGIN {batch = 1}
        size > 0 && size + $1 > 2147483648 {batch++; size = 0}
        {size += $1; print batch, $2}' > "$stage.batches"
    batches=$(tail -n 1 "$stage.batches" | cut -f 1)
    for ((batch = 1; batch <= batches; batch++)); do
      rm -rf "$stage"
      mkdir -p "$stage"
      awk -F '\t' -v batch="$batch" '$1 == batch {print $2}' "$stage.batches" |
        (cd apps/lake-site && xargs -d '\n' cp -l --parents -t "$stage")
      echo "batch $batch of $batches"
      jwt=$(curl -fsS -H @<(printf 'Authorization: Bearer %s' "$CLOUDFLARE_API_TOKEN") \
        "https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/pages/projects/duckdata-lake/upload-token" |
        jq -er .result.jwt)
      CF_PAGES_UPLOAD_JWT=$jwt timeout 29m pnpm exec wrangler pages project upload "$stage"
    done
    pnpm exec wrangler pages deploy apps/lake-site \
      --project-name=duckdata-lake --branch=main --commit-dirty=true
    if [[ "${1:-}" == --verify ]]; then
      uv run dd-flock verify ducklake:https://lake.mallard.fish/catalog.duckdb
    fi
