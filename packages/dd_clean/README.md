# dd-clean

## Documentation

The knowledge base, [`docs/knowledge-base`](../../docs/knowledge-base), is the canonical documentation of everything we
collect: what each table and column means, how a build gets there and how to query the result. Start from a producer's
README: [BLS](../../docs/knowledge-base/bls/README.md), [FFIEC](../../docs/knowledge-base/ffiec/README.md),
[FRED](../../docs/knowledge-base/fred/README.md), [GLEIF](../../docs/knowledge-base/gleif/README.md),
[US House](../../docs/knowledge-base/house/README.md), [ORCL](../../docs/knowledge-base/orcl/README.md),
[US Senate](../../docs/knowledge-base/senate/README.md).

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
  HMDA, lobbyist register and most House and Senate builds are polars, and every check is polars too. GLEIF, both
  chambers' lobbying filings and the lists of Members alone are built and checked in DuckDB SQL, over temp tables
  (`stage` and `swap` in `dd_clean/_sql.py`): the Golden Copy's nine tables are one snapshot, which takes 12 GB as
  frames, the House's twelve tables of lobbying filings another, the Senate's sixteen a third, the tables of both chambers'
  Members two more, and the code lists share the checks.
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
  - `house/disbursements.py`: the quarters, from the CSVs or the books, with `_disbursement_books.py` (the lines of a
    book), `_disbursement_tables.py` and `_disbursement_tables_build.py` (the other tables of a book, and their checks).
  - `house/disbursement_scans.py` and `house/printed_financial_disclosures.py`: the volumes GPO has scanned. Both make
    their tables with `_govinfo_scans.py` beside the two sources, which reads the catalogue records, the PDFs and the ALTO
    page texts, and reads the Senate's too.
  - `house/financial_disclosures/`: `_filings.py` (the Clerk's three lists as one), `_forms.py` (a PDF as it is drawn),
    `_trades.py`, `_schedules.py` and `_notices.py` (what the PDFs of each kind say), `_reading.py` (which PDFs are new),
    `_ptrs.py` and `_reports.py` (the tables made of them).
  - `house/foreign_travel/`: `_texts.py` (a file's reports and lines), `_lines.py` (headings, rows, names), `_dollars.py`
    (what a line spent), `_tables.py` (the tables' columns), `_write.py` (which report is current, the checks, and all
    tables replaced together; `documents` and `pages` grow).
  - `house/gift_travel.py`: the Clerk's lists, with `_places.py` (the country and state of a destination), `_trips.py` and
    `_trip_forms.py` (what the forms in the PDFs say).
  - `house/lobbying_disclosures/`: `_tables.py` (one SQL select per table), `__init__.py` (repairs the unreadable
    filings, builds all twelve from one snapshot, checks them, then replaces them together or not at all).
  - `house/members.py`: who sat in Congress, with `_biographies.py` (the Biographical Directory as it is printed),
    `_people.py` and `_people_tables.py` (every source's word on who served when, for which party). `_member_lists.py`
    writes its tables and those of `senate/members.py`, checked, together or not at all.
  - `house/post_employment.py` and `senate/post_employment.py`: who left each chamber. Both make their rows with
    `_post_employment.py`, which reads the offices' names.
  - `orcl/rcl/`: `_raw.py` (the raw tables' schemas), `_shared.py` (the register's entries, returns and names, matched
    once for all), `_registrants.py`, `_returns.py`, `_clients.py`, `_files.py`, `_accounts.py` and
    `_accounts_figures.py` (the figures a person read in the statements of accounts), `_write.py` (all thirteen from one
    snapshot: the register's tables are replaced together or not at all, those of the statements on their own).
  - `senate/disbursements.py`: the Report of the Secretary of the Senate, with `_typeset_pages.py` (words by their place
    on a page), `_disbursement_reader.py` (a report's accounts and lines), `_disbursement_lines.py` (the line tables, a
    transaction a report) and `_disbursement_pictures.py` (pages typed by a person).
  - `senate/financial_disclosures/`: `_pages.py` (reading eFD's HTML), `_reports.py` (reports, versions, files, notices),
    `_ptrs.py` (trades), `_annuals.py` (Parts 1 to 10).
  - `senate/gift_travel.py`: the Senate's gift travel filings, with `_gift_travel_first_pages.py`, the filings seen to
    open with an amendment cover sheet.
  - `senate/lobbying_disclosures/`: `_tables.py` (a select per table, in DuckDB SQL), `__init__.py` (the checks, and the swap
    of all tables in one transaction).
  - `senate/members.py`: today's Senators and committees, with `_history.py` (the Senate's historical pages).
- **[cyclopts](https://cyclopts.readthedocs.io/en/stable/) exposes it** (`dd_clean/cli.py`):
  `dd-clean bls|fred|ffiec|gleif|house|orcl|senate build`, of all of a source's tables or of the datasets
  (`ces`) and tables (`ces.monthly`) named, and `dd-clean bls describe`. A build first asks that every live file of the
  datasets it reads and writes is on this machine (`dd_flock.lakes.require`), and names the `just pull` to run if not.
- **Quality checks are part of the pipeline.** Each table's `*_checks` (`ces_checks`, `sources_checks`, HMDA's
  `raw_checks`, `band_checks` and `written_checks`, ...) runs before its write commits. Every
  invariant is a `refuse(...)` (`dd_clean/_polars.py`): unless the query for offending rows comes back empty, it raises
  a `CheckError` (an `AssertionError`) with the check's name and up to five of those rows, and the lake keeps its
  previous rows.
