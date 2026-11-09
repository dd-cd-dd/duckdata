default:
    @just --list

# Typecheck, format, and lint
check:
    uv run pyrefly check
    uv run ruff format
    uv run ruff check --fix
    uv run sqlfluff fix .

# Run unit tests
test:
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
