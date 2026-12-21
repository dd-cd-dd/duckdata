# dd-clean

## Documentation

The knowledge base, [`docs/knowledge-base`](../../docs/knowledge-base), is the canonical documentation of everything we
collect: what each table and column means, how a build gets there and how to query the result. Start from a producer's
README: [BLS](../../docs/knowledge-base/bls/README.md), [FFIEC](../../docs/knowledge-base/ffiec/README.md),
[FRED](../../docs/knowledge-base/fred/README.md).

## How the package works

`dd-clean` builds the lake's analysis-ready tables, `lake.data.<source>.<dataset>.<table>`, from the raw ones
`dd-scrape` lands in `lake.raw.<source>.<dataset>.<table>`. DuckDB is the lake's IO: rows cross between it and the
builds as Arrow, never as Python objects.

- **[narwhals](https://narwhals-dev.github.io/narwhals/) declares and orchestrates** (`dd_clean/_lake.py`). Every raw
  and data table is declared by its lake name, its columns in narwhals dtypes and its key: a `Table[S, F, D]`, or for
  the QCEW and HMDA data tables a descriptor of their own that adds fields to those. `scan` opens a table as a lazy
  narwhals frame over a DuckDB relation, at a given lake snapshot, and refuses it if its schema has drifted. The FRED
  tables and `oews.series` declare their columns as a closed `TypedDict`, and `scan` and `Table.staged` are the `TypeIs`
  gates from an untyped frame to a typed one, so pyrefly checks the columns of the frames their builds pass on (all but
  FRED `series`, whose list column it does not follow). The other BLS tables and HMDA's declare an `nw.Schema`, and
  their frames are not column-checked. The FRED metadata builds (`fred/_meta_*.py`) are
  narwhals expressions over those frames, compiled to SQL and run by DuckDB, collected once.
- **[polars](https://pola.rs/) does the rest of the wrangling** (`dd_clean/_polars.py`): the BLS, FRED observations
  and HMDA builds are lazy polars expressions, and every check is polars too. `read` pushes a build's projection and
  row filter, and only each raw file's current upload (`duckdata.current`), into DuckDB's scan of the lake and hands
  the rows over as an Arrow stream; `replace` streams the built rows back as Arrow batches and swaps them for the
  rows they supersede in one transaction.
- **One submodule per source**, split into private modules by table:
  - `bls/`: `_oews.py`, `_oews_series.py`, `_ces.py`, `_sae.py`, `_qcew.py`.
  - `fred/`: `_raw.py` (the raw tables' schemas), `_series.py` (`series.observations`), `_meta_series.py`,
    `_meta_releases.py`, `_meta_categories.py`, `_meta_sources.py`, `_meta_fred_tags.py`.
  - `ffiec/hmda/`: `_codes.py`, `_tables.py`, `_checks.py`, `_write.py`. A year of a loan-grain table does not fit in
    memory, so `_write.py` builds and checks it in bands of rowids and streams them, through a polars IO source, into
    one `insert` per table and year.
- **[cyclopts](https://cyclopts.readthedocs.io/en/stable/) exposes it** (`dd_clean/cli.py`):
  `dd-clean bls|fred|ffiec build`, and `dd-clean bls describe`.
- **Quality checks are part of the pipeline.** Each table's `*_checks` (`ces_checks`, `sources_checks`, HMDA's
  `raw_checks`, `band_checks` and `written_checks`, ...) runs inside its `write_*`, before the write commits. Every
  invariant is a `refuse(...)` (`dd_clean/_polars.py`): an inline `assert` that the query for offending rows comes back
  empty, failing with the check's name and up to five of those rows. A failed check raises `AssertionError` and the
  lake keeps its previous rows. Being `assert`s, they need a Python not run with `-O`.
