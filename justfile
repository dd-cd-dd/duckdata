# Every recipe runs from the repo root whatever the cwd, which the lake needs: duckdata/, .cache/
# and incubator/ are all cwd-relative. `.env` (cp .env.example .env) holds the catalog Postgres's
# PG* connection and FRED_API_KEY; just exports it to every recipe, which a bare `uv run` does not
# (that needs `--env-file .env` or `export UV_ENV_FILE=.env`).
set dotenv-load
set positional-arguments
set shell := ["bash", "-euo", "pipefail", "-c"]

# The lake.data tables each dataset's clean build writes (`dd-clean bls build --help` lists them),
# all of a dataset in one dd-clean process: two writers of one table conflict.
oews_tables := "oews.national_occupation oews.national_industry oews.national_ownership oews.state oews.metro oews.metro_division oews.nonmetro oews.series"
ces_tables := "ces.monthly ces.annual ces.diffusion ces.collection_rates"
sae_tables := "sae.state_monthly sae.state_annual sae.metro_monthly sae.metro_annual sae.metro_division_monthly sae.metro_division_annual sae.new_york_city_monthly sae.new_york_city_annual sae.diffusion_index"
qcew_tables := "qcew.national_quarterly qcew.state_quarterly qcew.county_quarterly qcew.msa_quarterly qcew.microsa_quarterly qcew.csa_quarterly qcew.national_annual qcew.state_annual qcew.county_annual qcew.msa_annual qcew.microsa_annual qcew.csa_annual"
fred_tables := "series.observations series.series series._releases series._categories series._sources series._fred_tags"
hmda_tables := "hmda.filers hmda.loans hmda.applicants hmda.underwriting hmda.repayment_terms hmda.origination_fees hmda.subject_properties hmda.census_tracts"

# One pinned wrangler for every Pages deploy and for notebooks-dev.
wrangler := "npx --yes wrangler@4.173.1"

_default:
    @"{{ just_executable() }}" --list --justfile "{{ justfile() }}"

# compose bind-mounts duckdata/postgres without creating it, and runs Postgres as UID:GID (default
# 1000:1000), so pass ours: the data directory stays ours to delete. Idempotent; a no-op when up.
[doc('Start the catalog Postgres (compose.yaml, on the PGPORT of .env) and wait until it is healthy')]
[group('lake')]
postgres:
    @test -f .env || { echo 'no .env: cp .env.example .env (then set FRED_API_KEY for FRED fetches)' >&2; exit 1; }
    @mkdir -p duckdata/postgres
    env UID="$(id -u)" GID="$(id -g)" docker compose up -d --wait

# `incubate init` is idempotent (egg.sql is all IF NOT EXISTS), so it is safe on an existing lake.
[doc('Hatch the lake if new, then apply pending incubator/V*.sql; run alone: it locks duckdata/incubator.duckdb')]
[group('lake')]
migrate: postgres
    uv run incubate init
    uv run incubate migrate

# Needs a migrated lake (`just migrate`), which this does not run itself: incubate locks
# duckdata/incubator.duckdb, so parallel refreshes would fail on it. One writer process per table:
# never split a dataset across processes, but different datasets may run in parallel shells
# (`just refresh qcew` beside `just refresh hmda`). A dataset's build starts only after its own
# fetch exited 0. A failure stops the run and says how to retry: BLS and HMDA rerun the same
# refresh (a fetch downloads only what the lake lacks, a build is idempotent), but a FRED fetch
# rerun starts over, so a dead FRED fetch continues with --resume, and a failed FRED build is
# rerun alone (the fetch landed). Stop on a 403. Never --force. fred-series builds
# series.observations and the five metadata tables beside it; series, _categories and _sources
# need fred-catalog landed once (and again for a series added since): run
# `just refresh fred-catalog fred-series` the first time. fanniemae (Fannie Mae's loan performance
# files, raw only, opt-in: hours and ~100 GB) stops at its first failure, and after a 4xx must not
# be rerun until the cause is fixed.
[doc('Fetch each dataset (oews ces sae qcew hmda fred-series fred-catalog fanniemae) into lake.raw and build its lake.data tables (BLS, HMDA and FRED series; fred-series needs fred-catalog landed once; fanniemae is raw only), in order')]
[group('lake')]
refresh +datasets: postgres
    #!/usr/bin/env bash
    set -euo pipefail
    for dataset in "$@"; do
      case "$dataset" in
        oews|ces|sae|qcew|hmda) ;;
        fred-series|fred-catalog) [[ -n "${FRED_API_KEY:-}" ]] || { echo "$dataset needs FRED_API_KEY in .env" >&2; exit 2; } ;;
        fanniemae) [[ -n "${FANNIE_MAE_CLIENT_ID:-}" && -n "${FANNIE_MAE_CLIENT_SECRET:-}" ]] || { echo "fanniemae needs FANNIE_MAE_CLIENT_ID and FANNIE_MAE_CLIENT_SECRET in .env" >&2; exit 2; } ;;
        *) echo "unknown dataset '$dataset': one of oews ces sae qcew hmda fred-series fred-catalog fanniemae" >&2; exit 2 ;;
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

# Wipes ~30 GB of downloads and the whole lake. Afterwards the lake is empty but migrated: refresh
# the datasets you need.
[confirm('Delete .cache/ (every download), duckdata/ (the lake, its catalog and migration state) and restart Postgres? [y/N]')]
[doc('Wipe the download cache and the lake, then restart Postgres and hatch an empty migrated lake')]
[group('lake')]
clean-slate: && migrate
    docker compose down
    rm -rf .cache/ duckdata/

# The catalog stores the data path as duckdata/, relative, so this only finds the parquet from the
# repo root. Writing here while a refresh runs conflicts with it; extra args go to harlequin.
[doc('Browse and query the lake in harlequin')]
[group('lake')]
harlequin *args: postgres
    uv run harlequin -a duckdb ducklake:postgres: "$@"

# Read-only (bar installing the JS workspace's node_modules) and needs no Postgres. Runs every
# checker and reports all failures, not just the first.
[doc('Typecheck, format-check and lint Python, SQL and the JS apps without changing a tracked file')]
[group('dev')]
check: _js-deps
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
fix: _js-deps && check
    -uv run ruff check --fix --quiet
    uv run ruff format
    -uv run sqlfluff fix . --quiet
    -pnpm exec vp run -r fix

# A test that needs a lake gets a database of its own on a throwaway Postgres container that the
# tests start themselves (conftest.py, testcontainers): Docker must be up, but not the compose
# Postgres, and no test reaches it or the developer's lake whatever PG* .env loads.
[doc('Run pytest with any pytest args (just test -q packages/dd_clean -k ces); with none, the console and MCP app unit tests too')]
[group('dev')]
test *args:
    #!/usr/bin/env bash
    set -euo pipefail
    uv run pytest "$@"
    if (( $# == 0 )); then
      "{{ just_executable() }}" --justfile "{{ justfile() }}" console-test
      "{{ just_executable() }}" --justfile "{{ justfile() }}" mcp-test
    fi

# The Neon providers take their keys as ephemeral input variables, never from the state or a plan file.
[doc('Run tofu in infra with the two Neon keys from .env as its input variables, e.g. `just tofu plan`')]
[group('dev')]
tofu *args:
    TF_VAR_neon_org_api_key="$NEON_ORG_API_KEY" TF_VAR_neon_personal_api_key="$NEON_PERSONAL_API_KEY" \
        tofu -chdir=infra "$@"

# Targeted (the domain, and so the script and token it depends on): the state also holds resources
# that only other branches declare, which a full plan from this one would destroy.
[doc('Compile infra/us-proxy.ts to infra/us-proxy.js and plan only the US proxy (tofu); `just us-proxy apply` deploys it')]
[group('dev')]
us-proxy command="plan": _js-deps
    pnpm exec tsc -p infra
    "{{ just_executable() }}" --justfile "{{ justfile() }}" tofu "$1" -target=cloudflare_workers_custom_domain.us_proxy

# Every app under apps/, from the one root lockfile, which this never rewrites.
[private]
_js-deps:
    pnpm install --frozen-lockfile

# The hardlinks need .lake on the same filesystem as duckdata/. Rerun after the lake changes: the
# console then reports the lake was republished.
[doc('Publish the local lake into apps/dd-console/.lake, served by vite at http://localhost:5173/')]
[group('console')]
console-lake: postgres
    uv run dd-flock build http://localhost:5173/duckdata/ --out apps/dd-console/.lake

[doc('Serve the lake console over the freshly published local lake on http://localhost:5173/')]
[group('console')]
console-dev: _js-deps console-lake
    pnpm exec vp run dd-console#dev

[doc('Run the console unit tests (vitest, real duckdb-wasm in Node); args filter them')]
[group('console')]
console-test *args: _js-deps
    pnpm exec vp run dd-console#test "$@"

[doc('Serve the chart dashboards on http://localhost:5173/ (vite; a new src/dashboards/<name>/Dashboard.svelte shows on reload)')]
[group('chart')]
chart-dev: _js-deps
    pnpm exec vp run dd-chart#dev

# The build is told its address, because every asset of the view is loaded by absolute URL from its
# own site. wrangler runs dist/_worker.js as Pages does (apps/dd-mcp/wrangler.jsonc), so <port>/mcp is the MCP endpoint and
# <port>/lake/ the relayed lake. `pnpm exec vp run dd-mcp#dev` serves the page alone, with reload.
[doc('Build the lake MCP app and serve it as Pages would on http://localhost:<port>/ (the MCP endpoint is /mcp)')]
[group('mcp')]
mcp-dev port="8788": _js-deps
    VITE_SITE_URL=http://localhost:{{ port }}/ pnpm exec vp run dd-mcp#build
    cd apps/dd-mcp && {{ wrangler }} pages dev --port {{ port }} --inspector-port $(({{ port }} + 1))

[doc('Run the lake MCP app unit tests (vitest in Node: the function, the tool directories, netgrep); args filter them')]
[group('mcp')]
mcp-test *args: _js-deps
    pnpm exec vp run dd-mcp#test "$@"

# With no URL it builds for, and serves, http://localhost:$DD_MCP_PORT/ (8790 unless set) under
# wrangler for the length of the run. Every check reads the published lake through the site.
[doc("Check a served lake MCP app with the official MCP client and plain HTTP (no browser): a URL ending in /, or a local build")]
[group('mcp')]
mcp-site url="": _js-deps
    #!/usr/bin/env bash
    set -euo pipefail
    url="{{ url }}"
    cd apps/dd-mcp
    if [[ -z "$url" ]]; then
      port=${DD_MCP_PORT:-8790}
      url=http://localhost:$port/
      VITE_SITE_URL=$url pnpm build
      # In a process group of its own, so the trap stops workerd too, not only npx.
      WRANGLER_SEND_METRICS=false setsid {{ wrangler }} pages dev --ip localhost --port "$port" \
        --inspector-port $((port + 1)) --show-interactive-dev-session=false > /dev/null 2>&1 &
      server=$!
      trap 'kill -- -$server' EXIT
      for _ in $(seq 60); do curl -sf "${url}kb/index.json" > /dev/null && break; sleep 1; done
    fi
    DD_MCP_SITE=$url pnpm exec vp test tests/site

# Only the build-chart stream runs these: the view in Claude's sandboxed frame, driven by the
# official MCP client and AppBridge. Playwright builds the app and serves it on $DD_MCP_E2E_PORT
# (8845 unless set) and the inspector on the next port.
[doc('Run the lake MCP app view tests (Playwright, headless Chromium; reads https://lake.mallard.fish); args go to playwright')]
[group('mcp')]
mcp-e2e *args: _js-deps
    pnpm exec vp run dd-mcp#e2e "$@"

[doc('Serve docs/ as the docs site on http://localhost:4321/ (astro dev; a new or edited doc shows on reload)')]
[group('docs')]
docs-dev: _js-deps
    pnpm exec vp run dd-docs#dev

# Playwright starts its own vite on 5173 (strictPort, never reusing one) and servers on 8841-8843.
[doc('Run the console end-to-end tests (Playwright, headless Chromium) on the published local lake; args go to playwright')]
[group('console')]
console-e2e *args: _js-deps console-lake
    pnpm exec vp run dd-console#e2e "$@"

# Builds notebook-site/ from apps/jupyterlite/ and notebooks/; needs the wheel (just notebooks-duckdb).
[private]
_notebooks-build:
    #!/usr/bin/env bash
    set -euo pipefail
    rm -rf notebook-site apps/jupyterlite/.cache .jupyterlite.doit.db
    uv run jupyter lite build --lite-dir apps/jupyterlite --output-dir notebook-site \
      --LiteBuildApp.config_file_paths=apps/jupyterlite
    cp apps/jupyterlite/404.html apps/jupyterlite/index.html notebook-site/

# wrangler's Pages emulation rather than `jupyter lite serve`, so a missing path gets 404.html and
# /lab/index.html redirects to /lab/ as published. The kernel still needs the internet: Pyodide
# comes from jsDelivr.
[doc('Build the JupyterLite site (no deploy) and serve it as Pages would on http://localhost:8844/ (or the port given)')]
[group('notebooks')]
notebooks-dev port="8844": _notebooks-build
    #!/usr/bin/env bash
    set -euo pipefail
    {{ wrangler }} pages dev notebook-site --port "$1"

# Not part of a site build: the wheel changes only with the lake's DuckDB or the kernel's Pyodide,
# and a site build fails without it.
[doc("Build the kernel's own duckdb (2.0.1 for Pyodide, httpfs and ducklake linked in) into dist/duckdb-pyodide: about 5 minutes cold")]
[group('notebooks')]
notebooks-duckdb:
    packages/duckdb_pyodide/build.sh

# Needs the internet and the wheel (just notebooks-duckdb): the kernel loads Pyodide from jsDelivr
# and both sides read https://lake.mallard.fish.
[doc("Build the JupyterLite site and check in headless Chromium that its kernel's duckdb reads the published lake as native DuckDB does")]
[group('notebooks')]
notebooks-duckdb-check: _js-deps _notebooks-build
    node packages/duckdb_pyodide/check.mjs

# Production: seven Pages projects, one host each (infra/cf.tf). Each publish-* recipe builds one
# site and deploys it with wrangler, which needs CLOUDFLARE_API_TOKEN. This deploys five of them,
# not the charts (just publish-chart) or the MCP app (just publish-mcp). The lake goes first, as the console and the notebooks read
# it. Rerun the recipe of whichever site failed.
[doc('Deploy all five sites: the lake, the landing page, the console, the notebooks and the docs (Cloudflare Pages); --verify diffs the published lake against the local one')]
[group('publish')]
publish *args: (publish-lake args) publish-site publish-console publish-notebooks publish-docs

# wrangler uploads only the files Cloudflare lacks, but one `pages deploy` cannot upload a whole
# lake (docs/dev/lake-patterns.md), so upload in batches of at most 2 GiB first: each batch is a
# directory of hardlinks with an upload token of its own, and a rerun resumes at the first batch
# that is not up. The deploy then finds every file present.
[doc('Stage the local lake into apps/lake-site/ and deploy it to https://lake.mallard.fish (Cloudflare Pages); --verify then diffs the published lake against the local one')]
[group('publish')]
publish-lake *args: postgres
    #!/usr/bin/env bash
    set -euo pipefail
    account=10268f9d5bc93c824a03ccf8f7be6595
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
        "https://api.cloudflare.com/client/v4/accounts/$account/pages/projects/duckdata-lake/upload-token" |
        jq -er .result.jwt)
      CF_PAGES_UPLOAD_JWT=$jwt timeout 29m {{ wrangler }} pages project upload "$stage"
    done
    CLOUDFLARE_ACCOUNT_ID=$account {{ wrangler }} pages deploy apps/lake-site \
      --project-name=duckdata-lake --branch=main --commit-dirty=true
    if [[ "${1:-}" == --verify ]]; then
      uv run dd-flock verify ducklake:https://lake.mallard.fish/catalog.duckdb
    fi

[doc('Deploy the landing page (site/) to https://mallard.fish (Cloudflare Pages)')]
[group('publish')]
publish-site:
    #!/usr/bin/env bash
    set -euo pipefail
    CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 {{ wrangler }} pages deploy site \
      --project-name=duckdata-site --branch=main --commit-dirty=true

# The build bakes in the lake's URL (VITE_LAKE_URL), which the console then reads cross-origin.
[doc('Build the lake console against https://lake.mallard.fish/ and deploy it to https://console.mallard.fish (Cloudflare Pages)')]
[group('publish')]
publish-console: _js-deps
    #!/usr/bin/env bash
    set -euo pipefail
    VITE_LAKE_URL=https://lake.mallard.fish/ pnpm exec vp run dd-console#build
    CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 {{ wrangler }} pages deploy apps/dd-console/dist \
      --project-name=duckdata-console --branch=main --commit-dirty=true

[doc('Build the JupyterLite site and deploy it to https://notebook.mallard.fish (Cloudflare Pages)')]
[group('publish')]
publish-notebooks: _notebooks-build
    #!/usr/bin/env bash
    set -euo pipefail
    CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 {{ wrangler }} pages deploy notebook-site \
      --project-name=duckdata-notebook --branch=main --commit-dirty=true

[doc('Build the chart dashboards and deploy them to https://chart.mallard.fish (Cloudflare Pages)')]
[group('publish')]
publish-chart: _js-deps
    #!/usr/bin/env bash
    set -euo pipefail
    pnpm exec vp run dd-chart#build
    CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 {{ wrangler }} pages deploy apps/dd-chart/dist \
      --project-name=duckdata-chart --branch=main --commit-dirty=true

# A branch other than main is a preview, https://<alias>.duckdata-mcp.pages.dev/, where Pages makes
# the alias from the branch name (lowercased, other characters as -, at most 28). main is
# production, https://mcp.mallard.fish/: a connector added in Claude points at one of these, and the
# build bakes that address into the view and the resource's declared origin. On main the docs go
# first: the knowledge base cites each file's docs.mallard.fish page, which must then exist.
# What is built is the checked-out tree, so the branch must be the checked-out one; production also
# needs a clean tree, and records the commit it was built from.
[doc('Build the lake MCP app for a branch (default: the checked-out one) and deploy it there (Cloudflare Pages); main is https://mcp.mallard.fish, after the docs')]
[group('mcp')]
[group('publish')]
publish-mcp branch=`git branch --show-current`: _js-deps
    #!/usr/bin/env bash
    set -euo pipefail
    branch="{{ branch }}"
    current=$(git branch --show-current)
    if [[ "$branch" != "$current" ]]; then
      echo "publish-mcp builds the checked-out tree, which is $current, not $branch" >&2
      exit 1
    fi
    commit=(--commit-hash="$(git rev-parse HEAD)")
    if [[ "$branch" == main ]]; then
      if ! git diff --quiet HEAD || [[ -n "$(git ls-files --others --exclude-standard)" ]]; then
        echo "publish-mcp main deploys production from a clean tree; commit or stash first" >&2
        exit 1
      fi
      url=https://mcp.mallard.fish/
      {{ just_executable() }} publish-docs
    else
      commit+=(--commit-dirty=true)
      alias=$(tr '[:upper:]' '[:lower:]' <<< "$branch" | sed -E 's/[^a-z0-9]+/-/g' | cut -c1-28 | sed -E 's/^-+|-+$//g')
      url=https://$alias.duckdata-mcp.pages.dev/
    fi
    cd apps/dd-mcp
    VITE_SITE_URL=$url pnpm build
    # The project, dist/ and the compatibility date come from apps/dd-mcp/wrangler.jsonc.
    CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 {{ wrangler }} pages deploy --branch="$branch" "${commit[@]}"
    echo "Deployed for ${url} (the connector URL is ${url}mcp)"

[doc('Build docs/ into the docs site and deploy it to https://docs.mallard.fish (Cloudflare Pages)')]
[group('publish')]
publish-docs: _js-deps
    #!/usr/bin/env bash
    set -euo pipefail
    pnpm exec vp run dd-docs#build
    CLOUDFLARE_ACCOUNT_ID=10268f9d5bc93c824a03ccf8f7be6595 {{ wrangler }} pages deploy apps/dd-docs/dist \
      --project-name=duckdata-docs --branch=main --commit-dirty=true
