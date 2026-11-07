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
