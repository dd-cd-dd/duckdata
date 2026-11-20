default:
    @just --list

# Typecheck, format, and lint
check: console-check
    uv run pyrefly check
    uv run ruff format
    uv run ruff check --fix
    uv run sqlfluff fix .

# Run unit tests
test: console-test
    uv run pytest

# Hatch and migrate the lake, then fetch the default BLS files into it
seed:
    uv run incubate init
    uv run incubate migrate
    uv run dd-scrape bls fetch

clean-slate:
    rm -rf .cache/
    rm -rf duckdata/

# Browse the lake in harlequin
ducklake-harlequin:
    uv run harlequin -a duckdb ducklake:sqlite:duckdata/catalog.sqlite

# Build the lake console's local lake (catalog.duckdb + hardlinked parquet) served by vite
console-lake:
    uv run dd-flock build http://localhost:5173/duckdata/ --out packages/dd_console/.lake

# Install the lake console's pinned JS dependencies
console-install:
    pnpm --dir packages/dd_console install --frozen-lockfile

# Serve the lake console and its local lake on http://localhost:5173/
console-dev: console-install console-lake
    pnpm --dir packages/dd_console dev

# Typecheck, lint and format-check the lake console
console-check: console-install
    pnpm --dir packages/dd_console check

# Run the lake console's unit tests
console-test: console-install
    pnpm --dir packages/dd_console test

# Run the lake console's end-to-end tests against the local lake
console-e2e: console-install console-lake
    pnpm --dir packages/dd_console e2e
