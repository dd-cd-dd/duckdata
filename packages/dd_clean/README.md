# dd-clean

## Documentation

The knowledge base, [`docs/knowledge-base`](../../docs/knowledge-base), is the canonical documentation of everything we
collect: what each table and column means, how a build gets there and how to query the result. Start from a producer's
README: [BLS](../../docs/knowledge-base/bls/README.md), [FFIEC](../../docs/knowledge-base/ffiec/README.md),
[FRED](../../docs/knowledge-base/fred/README.md), [GLEIF](../../docs/knowledge-base/gleif/README.md),
[ORCL](../../docs/knowledge-base/orcl/README.md).

## How the package works

`dd-clean` builds the lake's analysis-ready tables, `lake.data.<source>.<dataset>.<table>`, from the raw ones
`dd-scrape` lands in `lake.raw.<source>.<dataset>.<table>`. DuckDB is the lake's IO: rows cross between it and the
builds as Arrow, never as Python objects.

- **[narwhals](https://narwhals-dev.github.io/narwhals/) declares and orchestrates** (`dd_clean/_lake.py`). Every raw
  and data table is declared by its lake name, its columns in narwhals dtypes, its key and the columns that may be
  null: a `Table[F, D]`, or for the CES, QCEW and HMDA data tables a descriptor of their own. `scan` opens a table as a
  lazy narwhals frame over a DuckDB relation, at a given lake snapshot, and refuses it if its schema has drifted. The FRED
  and lobbyist register tables and `oews.series` declare their columns as a closed `TypedDict`, which `columns` turns
  into the schema, and `scan` and `Table.staged` are the `TypeIs` gates from an untyped frame to a typed one, so pyrefly
  checks the columns of the frames their builds pass on (all but those with a list column, such as FRED `series`, which
  it does not follow). The other BLS tables and HMDA's write their `nw.Schema` out, and their frames are not
  column-checked. The FRED metadata builds (`fred/_meta_*.py`) are narwhals expressions over those frames, compiled to
  SQL and run by DuckDB, collected once.
- **[polars](https://pola.rs/) does the rest of the wrangling** (`dd_clean/_polars.py`): the BLS, FRED observations,
  HMDA and lobbyist register builds are lazy polars expressions, and every check is polars too. GLEIF alone is
  built and checked in DuckDB SQL, over temp tables: the Golden Copy's nine tables are one snapshot, which takes 12 GB
  as frames, and its code lists share the checks.
  `read` pushes a build's projection and row filter, and the choice of each unit's current landing
  (`duckdata.current`), into DuckDB's scan of the lake and hands the rows over as an Arrow stream; `replace` streams the
  built rows back as Arrow batches and swaps them for the rows they supersede in one transaction; `replace_together`
  does so for several tables in one.
- **One submodule per source**, split into private modules by table:
  - `bls/`: `_oews.py`, `_oews_series.py`, `_ces.py`, `_sae.py`, `_qcew.py`.
  - `fred/`: `_raw.py` (the raw tables' schemas), `_series.py` (`series.observations`), `_meta_series.py`,
    `_meta_releases.py`, `_meta_catalog.py`, `_meta_categories.py`, `_meta_sources.py`, `_meta_fred_tags.py`.
  - `ffiec/hmda/`: `_codes.py`, `_tables.py`, `_checks.py`, `_write.py`. A year of a loan-grain table does not fit in
    memory, so `_write.py` builds and checks it in bands of rowids and streams them, through a polars IO source, into
    one `insert` per table and year.
  - `gleif/`: `_tables.py` (the tables' columns, GLEIF's codes with their IRIs, one SQL select per table), `_write.py`
    (all nine from one snapshot, checked, then replaced together or not at all), `_code_lists.py` (what the codes stand
    for: each list on its own).
  - `orcl/rcl/`: `_raw.py` (the raw tables' schemas), `_shared.py` (the register's entries, returns and names, matched
    once for all), `_registrants.py`, `_returns.py`, `_clients.py`, `_files.py`, `_accounts.py` and
    `_accounts_figures.py` (the figures a person read in the statements of accounts), `_write.py` (all thirteen from one
    snapshot: the register's tables are replaced together or not at all, those of the statements on their own).
- **[cyclopts](https://cyclopts.readthedocs.io/en/stable/) exposes it** (`dd_clean/cli.py`):
  `dd-clean bls|fred|ffiec|gleif|orcl build`, of all of a source's tables or of the datasets
  (`ces`) and tables (`ces.monthly`) named, and `dd-clean bls describe`. A build first asks that every live file of the
  datasets it reads and writes is on this machine (`dd_flock.lakes.require`), and names the `just pull` to run if not.
- **Quality checks are part of the pipeline.** Each table's `*_checks` (`ces_checks`, `sources_checks`, HMDA's
  `raw_checks`, `band_checks` and `written_checks`, ...) runs before its write commits. Every
  invariant is a `refuse(...)` (`dd_clean/_polars.py`): unless the query for offending rows comes back empty, it raises
  a `CheckError` (an `AssertionError`) with the check's name and up to five of those rows, and the lake keeps its
  previous rows.
