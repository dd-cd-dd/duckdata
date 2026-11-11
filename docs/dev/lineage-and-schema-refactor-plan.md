# Lineage and schema hierarchy refactor: implementation plan

> **Status (2026-11-11): both stages carried out.** Stage A is commit `2c9d843`, Stage B `6db8c64`;
> the rebuild of section 6 is run per lake, not recorded here. What follows is the plan as written, kept as the record of the old
> names, the reasoning and the concurrency tests: "today" and "new" in it are relative to the tree
> before Stage A, and migration file names such as `V4__bls_raw_qcew.sql` are the ones Stage B
> deleted. Current behaviour is in [ARCHITECTURE.md](ARCHITECTURE.md) and the package READMEs. One
> later change: a `--quarter` sink also inserts the quarters its partition lacks (`a60553d`),
> which section 2 already describes.

Two stages, then a full rebuild.

- **Stage A, lineage.** Replace the two stamps `dd_extracted_at` / `dd_src_modified_at` with three:
  `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at`. Table paths stay as they are today.
- **Stage B, hierarchy.** Move every table from `lake.<source>.<raw|data>.<prefix>_<table>` to
  `lake.<raw|data>.<source>.<dataset>.<table>` and thread the same hierarchy through the cache,
  the CLIs, tests, migrations and docs.
- **Rebuild.** Wipe `.cache/` and `duckdata/` (lake, catalog and migration state), migrate, then
  fetch and build full history, one agent per dataset in parallel.

No aliases, no rename migrations, no backwards compatibility: the old names disappear entirely.
This file is the only place allowed to keep spelling them (the closing greps exclude it).

Facts marked *verified* were run in the scratchpad on the repo's pinned stack (duckdb 2.0.0,
ducklake over a SQLite catalog, polars 2.1.0) while writing this plan.

## 1. Lineage model

### 1.1 The three columns

The definitions, in the user's words:

- **effective-date**: according to the data source, when the datapoint in question was meant to be
  available. A May publication date maps to a May effective date, even if it were actually
  published in June or revised in July.
- **as-at-date**: according to the data source, when the data was last modified. HTTP
  modified-at headers, or revision publish dates.
- **sourced-at**: when we started to fetch this batch of data from some source system (download
  timestamps etc). This is today's cache run directory stamp.

| Order | Column | DuckDB type | polars dtype | Null | Grain |
|---|---|---|---|---|---|
| 1 | `dd_effective_date` | `date` | `pl.Date` | never | per row |
| 2 | `dd_as_at_date` | `timestamptz` | `pl.Datetime("us", "UTC")` | never | per source file (per `filename` partition, or per quarter after a `--quarter` sink) |
| 3 | `dd_sourced_at` | `timestamptz` | `pl.Datetime("us", "UTC")` | never | per run that actually downloaded the rows |

The three are the last three columns, in this order, of every raw and every data table.
`dd_as_at_date` is a timestamp despite its name: change detection compares it for equality, to the
second, with an HTTP `Last-Modified` (section 2); a `date` would miss a same-day re-upload.

Never null is enforced by a constraint everywhere:

- Tables declared in a migration (QCEW raw, HMDA raw, all data tables) declare the three
  `not null`.
- Tables created by the sink with `create or replace table ... as` (every OEWS, CES and SAE raw
  table) get `alter table <t> alter column <c> set not null` for each of the three, inside the same
  transaction, straight after the CTAS. *Verified*: this works in one transaction, survives the
  next replace only if re-applied (so it is applied on every sink), and fails with
  `CatalogException ... the column has NULL values` (rolling the sink back) if a null slipped in.

### 1.2 Where names and types are defined

One home for the names, one for the frame dtypes; nothing else spells the strings.

`packages/duckdata/src/duckdata/__init__.py` (duckdb and stdlib only, no polars):

```python
EFFECTIVE_DATE: Final = "dd_effective_date"
"""``date``, never null: the first day of the month the source schedules the row's first release
in (reference period + the dataset's documented lag); the UTC date of ``dd_as_at_date`` for a row
with no period. Nominal: a late release or a revision never moves it."""
AS_AT_DATE: Final = "dd_as_at_date"
"""``timestamptz``, never null: the server's ``Last-Modified`` of the file that delivered the row.
An upper bound on when the row last changed, not a per-row revision date: sources restamp files
whose content did not change (see 1.6)."""
SOURCED_AT: Final = "dd_sourced_at"
"""``timestamptz``, never null: the start of the run that downloaded the row, whole UTC seconds ..."""
LINEAGE: Final = (EFFECTIVE_DATE, AS_AT_DATE, SOURCED_AT)
"""The last three columns of every raw and data table, in this order."""
```

`packages/dd_scrape/src/dd_scrape/_lineage.py` (new):

```python
LINEAGE_SCHEMA: Final = pl.Schema(
    {EFFECTIVE_DATE: pl.Date, AS_AT_DATE: pl.Datetime("us", "UTC"), SOURCED_AT: pl.Datetime("us", "UTC")}
)

def stamp(
    frame: pl.LazyFrame, *, effective_date: pl.Expr, as_at: datetime, sourced_at: datetime
) -> pl.LazyFrame:
    """``frame`` plus the three lineage columns, last, in ``LINEAGE`` order.

    ``effective_date`` may read ``frame``'s (already typed) columns. A naive ``as_at`` or
    ``sourced_at`` is a ``ValueError`` (polars would read it as UTC).
    """
```

- Every sink (`bls._common.sink_table`, `bls._qcew.replace_file_partition`,
  `hmda._lake.replace_file_partition`) calls `stamp`; the three inline `pl.lit(...)` pairs and
  the three naive-stamp guards go.
- `dd_clean` spells raw and data schemas with `**nw.Schema.from_polars(LINEAGE_SCHEMA)` (it
  already builds schemas with `nw.Schema.from_polars`) and selects with `*LINEAGE`.
- `stamp` aliases the expression to `EFFECTIVE_DATE` itself (`pl.date(...)` names its output
  `date`).
- Test fixtures stamp frames with `stamp` and the production `effective_date` function below, so
  a fixture cannot drift from the sink.

Import paths (one spelling each, so parallel packages agree):

- `EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, `LINEAGE`: `from duckdata import ...`, everywhere.
- `LINEAGE_SCHEMA`, `stamp`, `effective_date`: A1 re-exports all three from `dd_scrape.bls`
  (in `__all__`); `dd_clean` and the BLS tests import them from there, as `bls_table` is today.
  HMDA (`_lake.py`, `_schemas.py`, `test_hmda.py`) and `test_lineage.py` use
  `from dd_scrape._lineage import LINEAGE_SCHEMA, stamp`.
- `Run`, `RawFile`, `FetchResult`, `CACHE_ROOT`, `RUN_STAMP` (Stage B, 3.4): re-exported from
  `dd_scrape.bls` and `dd_scrape.ffiec.hmda`; only those two packages' modules and `test_run.py`
  import `dd_scrape._run` directly.

Renames that go with it (complete list; no other spelling survives):

| Today | New |
|---|---|
| `EXTRACTED_AT`, `SRC_MODIFIED_AT` (in `bls/_common.py` and `hmda/_schemas.py`) | deleted; import `EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, `LINEAGE` from `duckdata` |
| `Run.extracted_at` | `Run.sourced_at` |
| `RawFile.src_modified_at`, `FetchResult.src_modified_at` | `.as_at` |
| sink kwargs `extracted_at=`, `src_modified_at=` | `as_at=`, `sourced_at=` (the sink derives the effective date itself, see 1.4) |
| `store_raw(run, name, src_modified_at, chunks)` | `store_raw(run, name, as_at, chunks)` |
| `table_modified`, `raw_table_modified` (`bls/_common.py`) | `table_as_at`, `raw_table_as_at` |
| `partition_modified` (`bls/_qcew.py`, `hmda/_lake.py`) | `partition_as_at` |
| `served_modified`, `ListingEntry.modified`, `history_head`, `head` | unchanged: they name the HTTP header, not a lineage column |

### 1.3 Effective date: one philosophy

> `dd_effective_date` is the first day of the month in which the source schedules the first
> release of the datapoint: its reference period plus one documented lag per dataset. OEWS May
> 2025 is `2026-04-01` although it really came out on 2026-05-15 and whatever is revised later. A
> row the source labels with no period (a code list, a series catalogue, a title file) is defined
> as available when the source posted the file: the UTC calendar date of its own `dd_as_at_date`.

This is the user's "meant to be available ... even if it were actually published in June or
revised in July", at the month precision of that example. The lags, each a constant in
`effective_date` (1.4) and cited in the dataset's sourcing doc:

| Dataset | Rule | Source of the rule |
|---|---|---|
| CES, SAE | reference month + 1 month; the annual average `M13` of year Y is January Y+1 (it first exists with December's release) | Employment Situation / State Employment releases, the month after the reference month |
| OEWS | May of year Y -> April Y+1 | BLS FAQ: "generally released in late March or early April"; three of the last four releases were in April |
| QCEW | Q1 -> August Y, Q2 -> December Y, Q3 -> March Y+1, Q4 and the annual file -> June Y+1 | QCEW sourcing doc, "Typical months" and "Annual averages" rows |
| HMDA | activity year Y -> March 1, Y+1, snapshot and dynamic alike | the filing deadline, 12 CFR 1003.5(a) |

Consequences, the same for every dataset:

- It is derived from the row's period columns or the file name, plus the one constant rule above
  per dataset (and, for OEWS, the constant that the reference month `A01` is May). No release
  calendar is scraped or hand-kept; slips (the 2025 lapse), holidays and the pre-2021 schedules
  are deliberately ignored, so the value is nominal, not historical.
- For a period-labelled row, a revision or re-upload never moves it; that moves `dd_as_at_date`,
  and a refetch moves `dd_sourced_at`. It varies per row and sorts in period order; an annual row
  sorts with the last period it summarises (`M13` with `M12`, QCEW `A` with Q4).
- For a row with no period it **is** the as-at date, so it moves with every re-upload, including
  the content-free restamps of 1.6, and siblings disagree (`ce.period` `2019-11-01`, `ce.industry`
  `2026-11-10`). That is by definition, not a defect: the source gives nothing better for a code
  list. BLS stamps restamped files at the release minute, so for those it is the release day.
- Invariants the rebuild verifies: `dd_as_at_date <= dd_sourced_at` on every row;
  `dd_effective_date = (dd_as_at_date at time zone 'UTC')::date` on every row of a no-period
  table (always spelled with `at time zone 'UTC'`: a bare `::date` uses the session zone); on
  period rows `day(dd_effective_date) = 1`. Nothing relates a period row's effective date to its
  as-at date: QCEW zips are stamped a week before their release and old files are restamped
  years later.
- Period mapping is strict (`replace_strict`): an unknown period code raises in polars. A null
  `year` or period becomes a null date (`replace_strict` and `pl.date` pass nulls through,
  *verified*), which the `not null` constraint rejects, rolling the sink back.
- Because the fallback is a pure function of `dd_as_at_date`, a file skipped as unchanged can
  never hold a stale effective date; change detection needs no second condition.

Rejected, with the reason: (a) the first day of the reference period itself (`2025-05-01` for
OEWS May 2025). It restates the `year`/`period` columns, adds no information, and is not when
anything was meant to be available. (b) The actual scheduled day from BLS's release calendars:
not in any file we fetch, undocumented before about 2021, and a hand-kept table. (c) Deriving
the series catalogues' date from their `end_year`/`end_period`: a catalogue row is not a
datapoint. Open question 1 lets the user overrule (a); it is a change to one function, the
`effective_matches_period` checks and the docs.

### 1.4 The derivation, in code

One function for every BLS file, in `bls/_common.py`, exported from `dd_scrape.bls`:

```python
def effective_date(name: str, as_at: datetime) -> pl.Expr:
    """``dd_effective_date`` of the BLS file ``name``: per row where the file carries a period.

    ``ValueError`` for a ``name`` of no known shape: nothing falls through to the as-at date.
    """
```

Period rows share one shape: `k`, the scheduled release month counted in months after January of
the row's `year`, from a strict map of the period code; then
`pl.date(pl.col("year") + k // 12, k % 12 + 1, 1)`, with
`k = pl.col(<period column>).replace_strict(<map>, return_dtype=pl.Int32)`.

| `name.split(".")` matches | Period column, map to `k` | Result |
|---|---|---|
| `["oe", "data", *_]` | `period`: `{"A01": 15}` | April of `year + 1` |
| `["ce" \| "sm", "data", *_]` | `period`: `{"M01": 1, "M02": 2, ..., "M12": 12, "M13": 12}` | the month after; `M13` -> January of `year + 1` |
| `["oe", stem]`, `stem` fully matching `oesm([0-9]{2})all` | none | `pl.lit(date(2001 + YY, 4, 1), pl.Date)` (the workbook has no year column; the file name is the source's label) |
| `["qcew", stem]`, `stem` fully matching `[0-9]{4}_qtrly_singlefile` | `qtr`: `{"1": 7, "2": 11, "3": 14, "4": 17}` | August, December, March + 1, June + 1 |
| `["qcew", stem]`, `stem` fully matching `[0-9]{4}_annual_singlefile` | `qtr`: `{"A": 17}` | June of `year + 1` |
| `["oe" \| "ce" \| "sm", table]` (any other two-part name: mapping tables, `*.series`, `oe.release`) and `["qcew", stem]` with `stem` ending `_titles` | none | `pl.lit(as_at.astimezone(UTC).date(), pl.Date)` |
| anything else | | `raise ValueError` naming `name` |

Order matters: test the workbook and yearly-file patterns before the two-part fallback. The
year-less spelling `qcew.qtrly_singlefile` (dd_clean's `QcewFile`) is not a file name and raises:
fixtures pass the year-bearing name. `_common` cannot import the dataset modules' table lists
without a cycle, so shape matching is the mechanism.
The expression reads the typed columns (`year` is `Int16` in `DATA_SCHEMA` and in the QCEW
schemas), so `stamp` is applied after the cast `select`. *Verified*: the expression above gives
`Date` on the streaming engine (`(2025, M13)` -> `2026-01-01`), and a `pl.date` column streams
through `collect_batches` into a DuckLake CTAS as `DATE`.

Drift guard for the OEWS constant: `bls/_oews.py` raises `ValueError` (before the sink commits)
if any `oe.release` `description` does not start with `May ` (today: `('2025A01', 'May 2025')`).

HMDA has no shared function: `hmda._lake.replace_file_partition` passes
`pl.lit(date(file.year + 1, 3, 1), pl.Date)`. The sink already asserts every line starts
`<file.year>|`, so the file-name year is each row's `activity_year`.

Sink signatures after Stage A:

```python
# bls/_common.py
def sink_table(name: str, frame: pl.LazyFrame, rows: int, *, as_at: datetime, sourced_at: datetime) -> int
def replace_raw_table(db: BlsDatabase, name: str, src: Path, *, quoted: bool, as_at: datetime, sourced_at: datetime) -> int
# bls/_oews.py
def replace_history_table(name: str, src: Path, *, as_at: datetime, sourced_at: datetime) -> int
# bls/_qcew.py
def replace_file_partition(name: str, src: Path, *, as_at: datetime, sourced_at: datetime, qtr: Qtr | None = None) -> int
# hmda/_lake.py
def replace_file_partition(name: str, src: Path, *, as_at: datetime, sourced_at: datetime) -> int
```

(Keep each function's other parameters exactly as they are today; only the stamp kwargs change.)
`sink_table` and the QCEW sink call
`stamp(frame, effective_date=effective_date(name, as_at), as_at=as_at, sourced_at=sourced_at)`.
`sink_table` then runs the CTAS, the row-count check and the three `set not null` statements in
its one transaction.

### 1.5 Every table

Paths are the Stage B names (section 3). "fallback" = UTC date of `dd_as_at_date`. In every raw
table `dd_as_at_date` = the `Last-Modified` of the GET that delivered the file (for an OEWS
workbook and for QCEW/HMDA, of the zip) and `dd_sourced_at` = the run start; examples use values
held in the lake today, with `S` standing for the rebuild's run start (for example
`2026-11-11 18:00:00+00`).

**Raw**

| Table (`lake.raw.`...) | Source file | `dd_effective_date` | Example effective | Example as-at |
|---|---|---|---|---|
| `bls.oews.area`, `areatype`, `datatype`, `footnote`, `industry`, `occupation`, `release`, `sector`, `series` | `oe.<table>` | fallback | `2026-05-15` | `2026-05-15 14:00:00+00` |
| `bls.oews.seasonal` | `oe.seasonal` | fallback | `2018-10-12` | `2018-10-12 17:21:55+00` |
| `bls.oews.data_1_alldata` (and `data_0_current` if fetched by name) | `oe.data.1.AllData` | per row, `(year, period)`; `A01` (May) -> April of `year + 1` | `(2025, A01)` -> `2026-04-01` | `2026-05-15 14:00:00+00` |
| `bls.oews.oesm11all` .. `oesm25all` | `oe.oesm<YY>all` | constant from the file name, April of 20YY + 1 | `oesm24all` -> `2025-04-01` | `2026-05-15 13:22:15+00` |
| `bls.ces.datatype`, `footnote`, `industry`, `supersector`, `series` | `ce.<table>` | fallback | `2026-11-10` | `2026-11-10 13:30:00+00` |
| `bls.ces.period` | `ce.period` | fallback | `2019-11-01` | `2019-11-01 14:22:10+00` |
| `bls.ces.seasonal` | `ce.seasonal` | fallback | `2018-10-11` | `2018-10-11 13:03:30+00` |
| `bls.ces.data_0_allcesseries` (and any `ce.data.*` fetched by name) | `ce.data.0.AllCESSeries` | per row, `(year, period)`, the month after | `(2026, M10)` -> `2026-11-01`; `(2025, M13)` -> `2026-01-01`; `(1939, M01)` -> `1939-02-01` | `2026-11-10 13:30:00+00` |
| `bls.sae.area`, `data_type`, `footnote`, `industry`, `state`, `supersector`, `series` | `sm.<table>` | fallback | `2026-10-20` | `2026-10-20 14:00:00+00` |
| `bls.sae.period` | `sm.period` | fallback | `2020-05-29` | `2020-05-29 17:22:46+00` |
| `bls.sae.seasonal` | `sm.seasonal` | fallback | `2018-10-12` | `2018-10-12 17:40:57+00` |
| `bls.sae.data_1_alldata` (and any `sm.data.*` by name) | `sm.data.1.AllData` | per row, `(year, period)`, the month after | `(2026, M09)` -> `2026-10-01`; `(2025, M13)` -> `2026-01-01` | `2026-10-20 14:00:00+00` |
| `bls.qcew.qtrly_singlefile` | `qcew.<year>_qtrly_singlefile` | per row, `(year, qtr)`: Aug, Dec, Mar + 1, Jun + 1 | `(2026, 1)` -> `2026-08-01`; `(2025, 4)` -> `2026-06-01` | `2026-08-21 15:36:22+00` (2026 file) |
| `bls.qcew.annual_singlefile` | `qcew.<year>_annual_singlefile` | per row, June of `year + 1` | `2025` -> `2026-06-01` | `2026-08-21 13:12:50+00` |
| `bls.qcew.area_titles`, `industry_titles` | `qcew.<table>` | fallback | `2026-09-01` | `2026-09-01 16:54:14+00` |
| `bls.qcew.ownership_titles`, `size_titles`, `agglevel_titles` | `qcew.<table>` | fallback | `2021-08-13` | `2021-08-13 18:01:..+00` |
| `ffiec.hmda.lar`, `ffiec.hmda.ts` | `hmda.<snapshot\|dynamic>_<year>_<lar\|ts>` | constant per file, March 1 after the activity year; snapshot and dynamic of one year share it and differ in as-at | `hmda.snapshot_2025_lar` -> `2026-03-01`; `hmda.dynamic_2025_lar` -> `2026-03-01` | `2026-06-23 13:29:40+00`; `2026-11-08 12:00:30+00` |

`dd_sourced_at` example for every row above: `S`.

**Data (clean)**

| Table (`lake.data.`...) | Built from | `dd_effective_date` | `dd_as_at_date` | `dd_sourced_at` | Example |
|---|---|---|---|---|---|
| `bls.oews.national`, `bls.oews.geo` | one `raw.bls.oews.oesm<YY>all` per `year`; 1..n workbook rows merge into one | `max` over the merged rows (constant per workbook) = `make_date(year + 1, 4, 1)` | `max` over the merged rows (constant per `year`) | `max` over the merged rows | year 2024: `2025-04-01`, `2026-05-15 13:22:15+00`, `S` |
| `bls.ces.monthly` | up to 27 `raw.bls.ces.data_0_allcesseries` observations per key; labels from `industry`, `supersector` | `max` over the observations (one value per key) = the row's `date` + 1 month | `max` over the observations; `one_vintage` keeps it a table-wide constant | `max` over the observations | date `2026-10-01`: `2026-11-01`, `2026-11-10 13:30:00+00`, `S` |
| `bls.ces.annual` | as monthly, `M13` rows | `max` over the observations = `make_date(year + 1, 1, 1)` | as monthly | as monthly | 2025: `2026-01-01`, `2026-11-10 13:30:00+00`, `S` |
| `bls.qcew.quarterly` | one `raw.bls.qcew.qtrly_singlefile` row + three title lookups | the raw data row's, unchanged = the quarter's release month | the raw data row's | the raw data row's | 2026 Q1: `2026-08-01`, `2026-08-21 15:36:22+00`, `S` |
| `bls.qcew.annual` | one `raw.bls.qcew.annual_singlefile` row + title lookups | the raw data row's = `make_date(year + 1, 6, 1)` | the raw data row's | the raw data row's | 2025: `2026-06-01`, `2026-08-21 13:12:50+00`, `S` |

Rules behind the table, for any future clean table too:

- Lineage comes from the fact rows only. Joined label tables (CES industry/supersector, QCEW
  titles) contribute none: a title re-upload must not mask the data's vintage.
- A row-preserving build carries the three through; an aggregating build takes `max` of each.
- `dd_sourced_at` is never the build's own clock.
- New invariant in each `*_checks`, named `effective_matches_period`, asserting the "=" column
  above on every built row. The checks are narwhals expressions over a DuckDB relation, like the
  existing ones (no SQL path is added); offending rows are those matching, with
  `e = nw.col(EFFECTIVE_DATE)`, `y = nw.col("year").cast(nw.Int32)` and
  `ym = e.dt.year() * 12 + e.dt.month()`:
  - every table: `e.dt.day() != 1`, or-ed with the table's own condition below;
  - OEWS `national`, `geo`: `(e.dt.year() != y + 1) | (e.dt.month() != 4)`;
  - CES `monthly`: `ym != nw.col("date").dt.year() * 12 + nw.col("date").dt.month() + 1`;
  - CES `annual`: `(e.dt.year() != y + 1) | (e.dt.month() != 1)`;
  - QCEW `quarterly`: `ym != y * 12 + 3 * q + 5 + (q > 1).cast(nw.Int32)` with
    `q = nw.col("quarter").cast(nw.Int32)` (8, 12, 15, 18 months: Aug, Dec, Mar + 1, Jun + 1);
  - QCEW `annual`: `(e.dt.year() != y + 1) | (e.dt.month() != 6)`.
- `one_vintage` (CES) moves to `dd_as_at_date`. It is never applied to `dd_effective_date`.
- SAE and HMDA have no clean tables; none is added, and no empty `lake.data.bls.sae` or
  `lake.data.ffiec.hmda` schema is created.

### 1.6 What `dd_as_at_date` does and does not say

It is the server's `Last-Modified` for the delivering file: exactly the user's definition, and
what change detection needs. It is an upper bound on when a row last changed, not a per-row
revision date, because sources restamp files without changing them. The `AS_AT_DATE` docstring
and `ARCHITECTURE.md` (A12) say so with these live examples:

- all fifteen OEWS workbooks `oesm11all`..`oesm25all` read 2026-05-15 13:07-13:23 (BLS re-posts
  every older zip at each release), so 2011 data reads as modified in 2026;
- the HMDA snapshots for 2018-2024 all read 2025-11-21 (a re-upload with no content change);
- every CES file is restamped on Real Earnings day as well as Employment Situation day, whether
  or not payroll values changed.

HMDA also publishes a snapshot "published date" and data-cut date outside the files we fetch;
they are not used.

## 2. Change detection

The mechanism is unchanged; only names move.

- **Whole-table files (OEWS, CES, SAE).** Unless `--force`: `raw_table_as_at(name)` reads
  `epoch_us(max(dd_as_at_date))` of the file's table (`None` if the table is missing or empty),
  then one HEAD (`served_modified`, or `history_head` for a workbook). Equal -> `unchanged`: no
  download, no sink. Otherwise download and replace the table in one transaction.
- **Partitioned files (QCEW, HMDA).** `partition_as_at(name[, qtr])` reads
  `epoch_us(min(dd_as_at_date)), epoch_us(max(dd_as_at_date))` over `filename = ?` (and `qtr = ?`);
  it is the stamp if they are equal, `None` if there are no rows or they differ (a file whose
  quarters came from different uploads). Equal to the HEAD's `Last-Modified` -> `unchanged`.
  One stamp over a QCEW partition must mean that upload whole, so a `--quarter` sink replaces its
  quarter's rows and also inserts every quarter of the file the partition holds no row of (the
  held quarters are read inside the sink's transaction): `--quarter` on an empty partition sinks
  the whole file, and no sink leaves a partition of one upload short of a quarter. Without that
  a whole fetch after it would answer `unchanged` and never sink the rest.
- **Equality, not "newer"**: a rolled-back upload is re-sunk. No `If-Modified-Since`.
- `dd_effective_date` and `dd_sourced_at` take no part. An `unchanged` file keeps the
  `dd_sourced_at` of the run that downloaded it. The cache directory is never consulted.
- Timestamps are still read through `epoch_us(...)` (DuckDB hands `timestamptz` to Python only
  through pytz, which is not a dependency).
- After the wipe every file is "never sunk": the full fetch needs no `--force`.

One code change beyond the rename, in Stage B: the catalog probe in `raw_table_as_at`
(`bls/_common.py:433-440` today) matches on `(parent_schema, schema_name)`, which is ambiguous
once `oews` exists under both `raw.bls` and `data.bls`. It is replaced by `duckdata.tables`
(section 3.3).

## 3. Schema hierarchy

### 3.1 Layout

`lake.<layer>.<source>.<dataset>.<table>`, with `layer` in `raw | data`: DuckLake schemas nested
three deep.

```
lake
├── raw
│   ├── bls
│   │   ├── oews    area areatype datatype footnote industry occupation release seasonal sector
│   │   │           series data_1_alldata oesm11all .. oesm25all
│   │   ├── ces     datatype footnote industry period seasonal supersector series data_0_allcesseries
│   │   ├── sae     area data_type footnote industry period seasonal state supersector series
│   │   │           data_1_alldata
│   │   └── qcew    qtrly_singlefile annual_singlefile area_titles industry_titles
│   │               ownership_titles size_titles agglevel_titles
│   └── ffiec
│       └── hmda    lar ts
└── data
    └── bls
        ├── oews    national geo
        ├── ces     monthly annual
        └── qcew    quarterly annual
```

*Verified* on this stack: nested `create schema` (parents first; a missing parent is an error),
`create or replace table ... as` from a registered polars batch stream, `not null`, `set
partitioned by`, delete + `insert ... by name`, the same leaf table name in sibling schemas,
read-only attach, time travel, `ducklake_list_files('lake', '<table>', schema => 'raw.bls.oews')`
(full dotted path only). Things that bite:

- `duckdb_schemas().parent_schema` is only the immediate parent's name and
  `duckdb_tables().schema_name` only the leaf, so `raw.bls.oews` and `data.bls.oews` look the
  same. Every catalog query must go through `duckdata.tables` (3.3). Leaf table names also stop
  being unique (`series` three times, `annual` twice, `industry` three times).
- `use lake.raw.bls.oews` and `comment on table` at this depth are parser errors: always fully
  qualify (the code already does).
- On disk, nested schemas get UUID directories under `duckdata/`; the directory tree does not
  mirror the hierarchy.

### 3.2 Old name -> new name

Schemas:

| Today | New |
|---|---|
| `lake.bls`, `lake.bls.raw` | `lake.raw`, `lake.raw.bls`, `lake.raw.bls.oews`, `lake.raw.bls.ces`, `lake.raw.bls.sae`, `lake.raw.bls.qcew` |
| `lake.bls.data` | `lake.data`, `lake.data.bls`, `lake.data.bls.oews`, `lake.data.bls.ces`, `lake.data.bls.qcew` |
| `lake.hmda`, `lake.hmda.raw` | `lake.raw.ffiec`, `lake.raw.ffiec.hmda` |

Tables (all prefixes drop: the schema carries them):

| Today | New |
|---|---|
| `lake.bls.raw.oe_area` | `lake.raw.bls.oews.area` |
| `lake.bls.raw.oe_areatype` | `lake.raw.bls.oews.areatype` |
| `lake.bls.raw.oe_datatype` | `lake.raw.bls.oews.datatype` |
| `lake.bls.raw.oe_footnote` | `lake.raw.bls.oews.footnote` |
| `lake.bls.raw.oe_industry` | `lake.raw.bls.oews.industry` |
| `lake.bls.raw.oe_occupation` | `lake.raw.bls.oews.occupation` |
| `lake.bls.raw.oe_release` | `lake.raw.bls.oews.release` |
| `lake.bls.raw.oe_seasonal` | `lake.raw.bls.oews.seasonal` |
| `lake.bls.raw.oe_sector` | `lake.raw.bls.oews.sector` |
| `lake.bls.raw.oe_series` | `lake.raw.bls.oews.series` |
| `lake.bls.raw.oe_data_1_alldata` | `lake.raw.bls.oews.data_1_alldata` |
| `lake.bls.raw.oe_data_0_current` (by name only) | `lake.raw.bls.oews.data_0_current` |
| `lake.bls.raw.oe_oesm11all` .. `oe_oesm25all` | `lake.raw.bls.oews.oesm11all` .. `oesm25all` |
| `lake.bls.raw.ce_datatype` | `lake.raw.bls.ces.datatype` |
| `lake.bls.raw.ce_footnote` | `lake.raw.bls.ces.footnote` |
| `lake.bls.raw.ce_industry` | `lake.raw.bls.ces.industry` |
| `lake.bls.raw.ce_period` | `lake.raw.bls.ces.period` |
| `lake.bls.raw.ce_seasonal` | `lake.raw.bls.ces.seasonal` |
| `lake.bls.raw.ce_supersector` | `lake.raw.bls.ces.supersector` |
| `lake.bls.raw.ce_series` | `lake.raw.bls.ces.series` |
| `lake.bls.raw.ce_data_0_allcesseries` | `lake.raw.bls.ces.data_0_allcesseries` |
| `lake.bls.raw.ce_data_<stem>` (by name only) | `lake.raw.bls.ces.data_<stem>` |
| `lake.bls.raw.sm_area` | `lake.raw.bls.sae.area` |
| `lake.bls.raw.sm_data_type` | `lake.raw.bls.sae.data_type` |
| `lake.bls.raw.sm_footnote` | `lake.raw.bls.sae.footnote` |
| `lake.bls.raw.sm_industry` | `lake.raw.bls.sae.industry` |
| `lake.bls.raw.sm_period` | `lake.raw.bls.sae.period` |
| `lake.bls.raw.sm_seasonal` | `lake.raw.bls.sae.seasonal` |
| `lake.bls.raw.sm_state` | `lake.raw.bls.sae.state` |
| `lake.bls.raw.sm_supersector` | `lake.raw.bls.sae.supersector` |
| `lake.bls.raw.sm_series` | `lake.raw.bls.sae.series` |
| `lake.bls.raw.sm_data_1_alldata` | `lake.raw.bls.sae.data_1_alldata` |
| `lake.bls.raw.sm_data_<stem>` (by name only) | `lake.raw.bls.sae.data_<stem>` |
| `lake.bls.raw.qcew_qtrly_singlefile` | `lake.raw.bls.qcew.qtrly_singlefile` |
| `lake.bls.raw.qcew_annual_singlefile` | `lake.raw.bls.qcew.annual_singlefile` |
| `lake.bls.raw.qcew_area_titles` | `lake.raw.bls.qcew.area_titles` |
| `lake.bls.raw.qcew_industry_titles` | `lake.raw.bls.qcew.industry_titles` |
| `lake.bls.raw.qcew_ownership_titles` | `lake.raw.bls.qcew.ownership_titles` |
| `lake.bls.raw.qcew_size_titles` | `lake.raw.bls.qcew.size_titles` |
| `lake.bls.raw.qcew_agglevel_titles` | `lake.raw.bls.qcew.agglevel_titles` |
| `lake.hmda.raw.lar` | `lake.raw.ffiec.hmda.lar` |
| `lake.hmda.raw.ts` | `lake.raw.ffiec.hmda.ts` |
| `lake.bls.data.oews_national` | `lake.data.bls.oews.national` |
| `lake.bls.data.oews_geo` | `lake.data.bls.oews.geo` |
| `lake.bls.data.ces_monthly` | `lake.data.bls.ces.monthly` |
| `lake.bls.data.ces_annual` | `lake.data.bls.ces.annual` |
| `lake.bls.data.qcew_quarterly` | `lake.data.bls.qcew.quarterly` |
| `lake.bls.data.qcew_annual` | `lake.data.bls.qcew.annual` |

Names that do **not** change:

- Source file names, as the source spells them, on the CLI, in cache file names and in the
  `filename` partition column: `oe.series`, `oe.oesm25all`, `ce.data.0.AllCESSeries`,
  `sm.data_type`, `qcew.2024_qtrly_singlefile`, `hmda.snapshot_2025_lar`.
- `dd-scrape bls --db oe|ce|sm|qcew`: BLS's own database codes, the same vocabulary as the file
  names (they route a name to its dataset by the text before the first dot).
- `datatype` (CES) versus `data_type` (SAE): raw mirrors the source.

Names that change with the hierarchy:

| Today | New |
|---|---|
| `dd-clean bls build oews_national oews_geo ces_monthly ces_annual qcew_quarterly qcew_annual` | `dd-clean bls build oews.national oews.geo ces.monthly ces.annual qcew.quarterly qcew.annual` |
| `OewsTable = Literal["oews_national", "oews_geo"]`, `CesTable`, `QcewTable` | `Literal["oews.national", "oews.geo"]`, `Literal["ces.monthly", "ces.annual"]`, `Literal["qcew.quarterly", "qcew.annual"]` |
| temp stage table `f"{table}_stage"` | `f"{table.replace('.', '_')}_stage"` (`oews_national_stage`: a temp table name cannot hold a dot) |
| `dd-scrape hmda discover\|fetch` | `dd-scrape ffiec hmda discover\|fetch` |
| package `dd_scrape.hmda` | `dd_scrape.ffiec.hmda` (`git mv`), with `dd_scrape/ffiec/__init__.py` holding the `ffiec` cyclopts app that registers `hmda.app` |
| `BLS_RAW`, `BLS_DATA`, `HmdaFile.table`'s literal | deleted; every path comes from `duckdata.table` |

### 3.3 Helpers

All in `packages/duckdata/src/duckdata/__init__.py` (duckdb and stdlib only):

```python
type Layer = Literal["raw", "data"]
type DataSet = Literal["bls.oews", "bls.ces", "bls.sae", "bls.qcew", "ffiec.hmda"]
"""``<source>.<dataset>`` as one literal, so an invalid pair cannot be spelled."""

def table(layer: Layer, dataset: DataSet, name: str) -> str:
    """``lake.<layer>.<source>.<dataset>.<name>``: ``table("raw", "bls.oews", "series")``."""
    return f"lake.{layer}.{dataset}.{name}"

def tables(con: duckdb.DuckDBPyConnection, layer: Layer, dataset: DataSet) -> list[str]:
    """The table names in ``lake.<layer>.<dataset>``, sorted; ``duckdb.CatalogException`` if the
    schema does not exist (the lake is not migrated)."""
```

`tables` is the only catalog query in the workspace's source; `incubate` deliberately does not
depend on `duckdata`, so `packages/incubate/tests/test_incubate_end_to_end.py` inlines the same
CTE. Its SQL (*verified*: no row = no such
schema, one `(NULL,)` row = empty schema):

```sql
with recursive s(oid, path) as (
    select oid, schema_name from duckdb_schemas()
    where database_name = 'lake' and parent_schema_oid is null
    union all
    select c.oid, s.path || '.' || c.schema_name
    from duckdb_schemas() c join s on c.parent_schema_oid = s.oid
    where c.database_name = 'lake'
)
select t.table_name
from s left join duckdb_tables() t on t.schema_oid = s.oid and t.database_name = 'lake'
where s.path = ?            -- f"{layer}.{dataset}"
order by all
```

Callers:

- `bls._common.raw_table_as_at(name)`: `bare not in tables(con, "raw", dataset)` -> `None`; the
  `CatalogException` keeps its "run `incubate migrate`" message.
- `dd_clean.bls.oews_years(con)`: `[2000 + int(t[4:6]) for t in tables(con, "raw", "bls.oews") if
  re.fullmatch(r"oesm[0-9]{2}all", t)]`.
- Tests that list tables (`test_oews.py:73-78`,
  `test_qcew.py:317-318`, `test_hmda.py:433-450`, `test_clean_*`'s `duckdb_tables` queries).

BLS file name -> table, in `bls/_common.py` (keeps its name, loses `BLS_RAW`):

```python
BLS_DATASETS: Final[Mapping[Prefix, DataSet]] = {
    "oe": "bls.oews", "ce": "bls.ces", "sm": "bls.sae", "qcew": "bls.qcew",
}

def bls_dataset(name: str) -> DataSet:
    prefix = name.partition(".")[0]
    if prefix not in BLS_DATASETS:      # narrows str to Prefix: strict pyrefly passes (verified);
        raise ValueError(...)           # BLS_DATASETS.get(prefix) is bad-argument-type
    return BLS_DATASETS[prefix]
def bls_table(name: str) -> str:
    """``oe.data.1.AllData`` -> ``lake.raw.bls.oews.data_1_alldata``."""
    # table("raw", bls_dataset(name), <name after its first dot>.lower().replace(".", "_"))
```

`_qcew.qcew_table` is unchanged in logic (drop the year, then `bls_table`):
`qcew.2024_qtrly_singlefile` -> `lake.raw.bls.qcew.qtrly_singlefile`.
`HmdaFile.table` becomes `table("raw", "ffiec.hmda", self.kind)`. `dd_clean` builds every
`Table.name` with `table("data", ...)` or `bls_table(...)`.

### 3.4 Cache layout and the run model

```
.cache/raw/<source>/<dataset>/<dd_sourced_at as %Y%m%dT%H%M%SZ>/<source file name>_<dd_as_at_date as %Y%m%dT%H%M%SZ>.gz

.cache/raw/bls/oews/20261111T180000Z/oe.series_20260515T140000Z.gz
.cache/raw/bls/oews/20261111T180000Z/oe.oesm25all_20260515T130817Z.gz
.cache/raw/bls/ces/20261111T180000Z/ce.data.0.AllCESSeries_20261110T133000Z.gz
.cache/raw/bls/sae/20261111T180005Z/sm.series_20261020T140000Z.gz
.cache/raw/bls/qcew/20261111T180010Z/qcew.2026_qtrly_singlefile_20260821T153622Z.gz
.cache/raw/ffiec/hmda/20261111T180012Z/hmda.dynamic_2025_lar_20261108T120030Z.gz
```

The cache mirrors the lake path of what it feeds (`raw/<source>/<dataset>`); the directory stamp
is `dd_sourced_at` and the file stamp `dd_as_at_date`, so a cache path states two of the three
lineage values. It stays lineage only: nothing reads an earlier run.

One definition replaces the duplicated ones, in new `packages/dd_scrape/src/dd_scrape/_run.py`:

```python
CACHE_ROOT: Final = Path(".cache")
RUN_STAMP: Final = "%Y%m%dT%H%M%SZ"

class Run(NamedTuple):
    sourced_at: datetime      # whole UTC seconds: every row's dd_sourced_at
    cache: Path
    def dir(self, dataset: DataSet) -> Path:
        return self.cache.joinpath("raw", *dataset.split("."), f"{self.sourced_at:{RUN_STAMP}}")

class RawFile(NamedTuple):
    path: Path                # run.dir(dataset) / "<name>_<as_at stamp>.gz"
    as_at: datetime

class FetchResult(NamedTuple):   # the one in bls/_common.py today, src_modified_at -> as_at
    name: str
    status: Literal["downloaded", "unchanged"]
    as_at: datetime
    bytes: int
    rows: int
    table: str
```

- Deleted: `CACHE_ROOT`, `RUN_STAMP`, `Run`, `RawFile`, `FetchResult` in `bls/_common.py`, and
  their copies in `hmda/_files.py` and `hmda/_lake.py`. `bls/__init__.py` and
  `ffiec/hmda/__init__.py` re-export them from `_run`.
- `store_raw(run, name, as_at, chunks)` writes to `run.dir(bls_dataset(name))`. HMDA's download
  and its `tempfile.TemporaryFile(dir=...)` use `run.dir("ffiec.hmda")`.
- Both `fetch` commands create, up front, `run.dir(d).mkdir(parents=True)` for each distinct
  dataset in the todo list, **without** `exist_ok` (two runs of one dataset in one second must
  not share a directory). One `bls fetch` over several datasets shares one `sourced_at` across
  its dataset directories.
- Per-dataset directories mean per-dataset processes started in the same second no longer
  collide on `mkdir`.

## 4. Migrations, rewritten from scratch (Stage B)

Stage A only edits the lineage columns in today's V2, V4, V5, V6, V7 in place. Stage B deletes
V1-V7 and writes the set below; `incubator/egg.sql` and `incubator/__init__.py` do not change.
Both test `conftest.py` files glob `V*__*.sql` by integer version and follow automatically. Every
declared table ends:

```sql
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
```

| File | Contents |
|---|---|
| `V1__lake.sql` | `call lake.set_option('target_file_size', '20MB');` (before any table), then `create schema` for `lake.raw`, `lake.data`, `lake.raw.bls`, `lake.raw.ffiec`, `lake.data.bls`, in that order. Comment: layer, then source; datasets come in their own files. |
| `V2__raw_bls_oews.sql` | `create schema lake.raw.bls.oews;` only. Comment: one table per `oe.*` file, created or replaced whole by every sink, so none is declared; the sink sets the lineage columns `not null`. |
| `V3__raw_bls_ces.sql` | `create schema lake.raw.bls.ces;` only, same comment. |
| `V4__raw_bls_sae.sql` | `create schema lake.raw.bls.sae;` only, same comment. |
| `V5__raw_bls_qcew.sql` | `create schema lake.raw.bls.qcew;` then the seven tables of today's V4 under their new names (`qtrly_singlefile`, `annual_singlefile`, `area_titles`, `industry_titles`, `ownership_titles`, `size_titles`, `agglevel_titles`): the same columns, `filename`, then the three lineage columns; then `alter table ... set partitioned by (filename)` on each. |
| `V6__raw_ffiec_hmda.sql` | `create schema lake.raw.ffiec.hmda;` then `lar` (99 source columns, `filename`, lineage) and `ts` (10 source columns, `filename`, lineage) from today's V5; `set partitioned by (filename)` on both. |
| `V7__data_bls_oews.sql` | `create schema lake.data.bls.oews;` then `national` and `geo` from today's V2. |
| `V8__data_bls_ces.sql` | `create schema lake.data.bls.ces;` then `monthly` and `annual` from today's V6. |
| `V9__data_bls_qcew.sql` | `create schema lake.data.bls.qcew;` then `quarterly` and `annual` from today's V7. |

Plain `create schema` / `create table` (no `if not exists`): the lake is always built from an
empty state. Carry each table's explanatory header comment over, rewritten for the new names.
The schema-equality tests (`test_qcew.py:305`, `test_hmda.py:433`, `test_clean_qcew.py:247,265`
and their OEWS/CES equivalents) are what prove each DDL matches its Python schema.

## 5. Work packages

Rules for both stages:

- Do not edit a file you do not own. Code against the interfaces in sections 1-3; they are
  final. If an interface seems wrong, stop and report rather than improvise.
- Package 0 of a stage runs first, alone. Packages 1..n then run in parallel. The tree only has
  to be green at the stage gate, which runs last, alone.
- Stage gate (the integrator): `just check` (pyrefly 0 errors; ruff; sqlfluff), `just test` (267
  tests today, about 115 s, offline), the greps below (`git grep`, so only tracked files are
  searched: `.claude/worktrees/` holds 17 old copies of the tree that a plain `grep -r` would
  hit), then commit: one commit per work package
  (its owned files; title says what, body says why, with the attribution trailer), then nothing
  left uncommitted.
- Repo rules hold throughout: 100% typed, no `cast`, no `Any`, no `type: ignore`; cyclopts;
  `Literal` over enums; NamedTuple/TypedDict over attrs; no nulls where they do not belong; dense
  functions over scattered helpers (the only new functions are the ones named in this plan).
- `site/index.html` and `scripts/` were checked: they name no lineage column, schema or table,
  and are not edited. They are listed under the shared docs package so someone owns re-checking.

### Stage A: lineage (paths unchanged)

| Pkg | Owns (only these files) | Work |
|---|---|---|
| **A0** foundation, first | `packages/duckdata/src/duckdata/__init__.py`, `packages/duckdata/README.md`, `packages/duckdata/tests/test_duckdata_lake.py`; new `packages/dd_scrape/src/dd_scrape/_lineage.py`, new `packages/dd_scrape/tests/test_lineage.py` | Add `EFFECTIVE_DATE`, `AS_AT_DATE`, `SOURCED_AT`, `LINEAGE` (1.2). Add `LINEAGE_SCHEMA` and `stamp`; test column order, dtypes, tz conversion to UTC, naive stamps rejected, a per-row expression, and that an unaliased `pl.date(...)` expression still lands as `dd_effective_date`. |
| **A1** BLS shared + time.series scrape | `dd_scrape/bls/_common.py`, `bls/_oews.py`, `bls/_ces.py`, `bls/__init__.py`; `dd_scrape/tests/test_common.py`, `test_oews.py`, `test_ces.py`, `test_cli.py` | Delete the two old constants; rename per 1.2 (`Run.sourced_at`, `RawFile.as_at`, `FetchResult.as_at`, kwargs, `table_as_at`, `raw_table_as_at`). Add `effective_date(name, as_at)` with **all** rows of the 1.4 table (QCEW's included); re-export it, `stamp` and `LINEAGE_SCHEMA` from `dd_scrape.bls` (1.2). The `oe.release` May guard (1.4). `sink_table` uses `stamp` and sets the three columns `not null` in its transaction. Update the fetch docstring/help and result line. Tests: per-row effective dates for `oe.data.*`, `ce.data.*`, `sm.data.*` (M12 and M13 both January of the next year), the workbook constant, the fallback, an unknown period raising, an unknown name shape (`qcew.qtrly_singlefile`, `xx.series`) raising, a null `year` and a null period each reaching `sink_table` and rolled back by `not null`, `not null` on a CTAS table, the `oe.release` guard. |
| **A2** QCEW scrape | `dd_scrape/bls/_qcew.py`; `dd_scrape/tests/test_qcew.py`; `incubator/V4__bls_raw_qcew.sql` | Sink via `stamp` + `effective_date` (imported from `_common`); `partition_as_at`; V4's seven tables get the three columns. Tests: quarter and annual effective dates, title fallback, `--quarter` re-sink, change detection. |
| **A3** HMDA scrape | `dd_scrape/hmda/__init__.py`, `_files.py`, `_lake.py`, `_schemas.py`; `dd_scrape/tests/test_hmda.py`; `incubator/V5__hmda_raw.sql` | Delete its two constants; `SCHEMAS` ends with `LINEAGE_SCHEMA`; renames per 1.2; sink via `stamp` with `pl.lit(date(file.year + 1, 3, 1), pl.Date)`; `partition_as_at`; V5. Tests: effective date per file year, snapshot and dynamic share it. |
| **A4** clean OEWS | `dd_clean/bls/_oews.py`; `dd_clean/tests/test_clean_oews.py`; `incubator/V2__bls_data_oews.sql` | Schemas end with `LINEAGE_SCHEMA`; `_rows` selects `*LINEAGE` (the existing `.max()` then covers them); `effective_matches_period` check; V2. |
| **A5** clean CES | `dd_clean/bls/_ces.py`; `dd_clean/tests/test_clean_ces.py`; `incubator/V6__bls_data_ces.sql` | Same; `nw.col(*LINEAGE).max()`; `one_vintage` on `AS_AT_DATE`; `effective_matches_period`; V6. |
| **A6** clean QCEW | `dd_clean/bls/_qcew.py`; `dd_clean/tests/test_clean_qcew.py`; `incubator/V7__bls_data_qcew.sql` | Same; carry `*LINEAGE` from the data row; `effective_matches_period`; V7. The test's `LINEAGE` fixture constant is renamed (it would shadow the import) and stamps with `stamp` + `effective_date`, passing the year-bearing file name it already builds for `filename` (`qcew.2025_qtrly_singlefile`), never the year-less `QcewFile`. |
| **A7** clean shared | `dd_clean/bls/__init__.py`, `dd_clean/cli.py`, `dd_clean/_lake.py`; `dd_clean/tests/conftest.py`, `test_clean_cli.py`, `test_clean_lake.py` | `conftest.RAW` stamps each fixture with `stamp(df.lazy(), effective_date=effective_date(name, AS_AT), as_at=AS_AT, sourced_at=SOURCED)` (`EXTRACTED`/`SRC_MODIFIED` become `SOURCED`/`AS_AT`), `name` being a real file name (a yearly QCEW fixture uses its year-bearing name; the year-less one raises); describe-output assertions spell the three columns; help text. |
| **A8** docs OEWS | `docs/sourcing/bls/OEWS_*.md`, `docs/knowledge-base/bls/oews/*`, `docs/dev/oews-*.md` | Replace the two stamps with the three everywhere, with section 1's definitions, the OEWS rows of 1.5 and, in the sourcing doc's update-frequency table, the dataset's release rule of 1.3 (A9-A11 likewise). |
| **A9** docs CES + SAE | `docs/sourcing/bls/CES_*.md`, `SAE_*.md`, `docs/knowledge-base/bls/ces/*`, `docs/knowledge-base/bls/sae/*`, `docs/dev/ces-*.md` | Same, CES and SAE rows. |
| **A10** docs QCEW | `docs/sourcing/bls/QCEW_*.md`, `docs/knowledge-base/bls/qcew/*`, `docs/dev/qcew-*.md` | Same, QCEW rows. |
| **A11** docs HMDA | `docs/sourcing/ffiec/*`, `docs/knowledge-base/ffiec/hmda/*`, `docs/dev/hmda-extraction-plan.md` | Same, HMDA rows. |
| **A12** docs shared | `README.md`, `docs/CLAUDE.md`, `docs/sourcing/bls/README.md`, `docs/dev/ARCHITECTURE.md`, `docs/dev/ducklake-streaming-sink.md`, `docs/dev/duckdata-lake-tooling.md`, `docs/dev/incubate-plan.md`, `packages/dd_scrape/README.md`, `packages/dd_clean/README.md`, `packages/incubate/README.md`, `packages/*/pyproject.toml` descriptions, `site/index.html` | Same; ARCHITECTURE.md gains the lineage model (1.1, 1.3, 1.6) as the canonical prose. |
| **A-gate** last | none of its own; fixes land in the owning package's files | Gate + grep: `git grep -nE "dd_extracted_at\|dd_src_modified_at\|EXTRACTED_AT\|SRC_MODIFIED_AT\|extracted_at\|src_modified_at\|table_modified\|partition_modified" -- . ':!docs/dev/lineage-and-schema-refactor-plan.md'` is empty. Commit the packages, then this plan file (untracked today) as its own commit. |

Sequencing: A0, then A1-A12 in parallel, then A-gate. A2-A7 import names A0 and A1 define
(`stamp`, `LINEAGE_SCHEMA`, `effective_date`, `Run.sourced_at`, `RawFile.as_at`); they code against
this plan and cannot run their own tests green until A1 lands, which is why the gate is last.
If agents are scarce, run A1 right after A0 and before the rest.

### Stage B: hierarchy (after Stage A is committed)

| Pkg | Owns (only these files) | Work |
|---|---|---|
| **B0** foundation, first | `packages/duckdata/src/duckdata/__init__.py`, `packages/duckdata/README.md`, `packages/duckdata/tests/*`; new `packages/dd_scrape/src/dd_scrape/_run.py`; all of `incubator/V*.sql` (delete V1-V7, add V1-V9 per section 4); `packages/incubate/tests/test_incubate_end_to_end.py`; `.gitignore`; `justfile`; root `pyproject.toml`; new `packages/dd_scrape/tests/test_run.py` | `open_lake` runs `set ducklake_max_retry_count = 100` on every connection (6.3), with a test reading it back from `duckdb_settings()`. `Layer`, `DataSet`, `table`, `tables` (3.3) with tests on a nested scratch lake (raw vs data twins, empty schema, missing schema). `_run.py` (3.4) and `test_run.py`: `Run.dir` for each `DataSet`, one `sourced_at` shared across dataset directories, the stamp format. Migrations. The end-to-end test lists expected `(path, table)` pairs with the recursive CTE of 3.3 inlined (`incubate` does not depend on `duckdata`) and the new file list; partition-key count stays `("filename", 9)`. `.gitignore`: `raw/` -> `/raw/` (a bare rule would ignore any future tracked directory named `raw`). `justfile` `seed` unchanged unless a command name it uses changed. `pyproject.toml:80`: keep `extend-immutable-calls` pointing at wherever `FetchArgs` lives (it does not move). |
| **B1** BLS shared + time.series scrape | `dd_scrape/bls/_common.py`, `bls/_schemas.py`, `bls/_oews.py`, `bls/_ces.py`, `bls/__init__.py`, `dd_scrape/cli.py`, `dd_scrape/__init__.py`; `dd_scrape/tests/conftest.py`, `test_common.py`, `test_oews.py`, `test_ces.py`, `test_cli.py` | Delete `BLS_RAW`, `CACHE_ROOT`, `RUN_STAMP`, `Run`, `RawFile`, `FetchResult` (import from `_run`); `BLS_DATASETS`, `bls_dataset`, new `bls_table`; `raw_table_as_at` through `duckdata.tables`; `store_raw` into `run.dir(bls_dataset(name))`; `fetch` creates the per-dataset run directories; help text and the cache regexes in `test_cli.py:97,178` (`\.cache/raw/bls/<dataset>/\d{8}T\d{6}Z`). `dd_scrape/cli.py` registers `bls.app` and `ffiec.app` (B3 provides `dd_scrape.ffiec.app`) and its help names `lake.raw.bls.*` and `lake.raw.ffiec.hmda`. |
| **B2** QCEW scrape | `dd_scrape/bls/_qcew.py`; `dd_scrape/tests/test_qcew.py` | Imports from `_run`; docstrings and test literals to `lake.raw.bls.qcew.*`; `ducklake_list_files(..., schema => 'raw.bls.qcew')`; catalog assertions through `duckdata.tables`. |
| **B3** HMDA scrape | `git mv dd_scrape/hmda dd_scrape/ffiec/hmda`; new `dd_scrape/ffiec/__init__.py`; `dd_scrape/tests/test_hmda.py` | `ffiec` app (`dd-scrape ffiec hmda discover\|fetch`); drop its `CACHE_ROOT`/`RUN_STAMP`/`Run`/`RawFile`/`FetchResult` copies for `_run`; `HmdaFile.table` via `duckdata.table`; cache under `run.dir("ffiec.hmda")`; tests' paths, cache assertions (`:181,722,765,791,803`) and catalog query (`:433-450`). |
| **B4** clean OEWS | `dd_clean/bls/_oews.py`; `dd_clean/tests/test_clean_oews.py` | Drop `BLS_DATA`; `OewsTable` literals; `Table.name` via `table("data", "bls.oews", ...)`; `oews_years` via `duckdata.tables`; stage name; messages. |
| **B5** clean CES | `dd_clean/bls/_ces.py`; `dd_clean/tests/test_clean_ces.py` | Same for `CesTable` and `table("data", "bls.ces", ...)` (it no longer imports `BLS_DATA` from `_oews`); stage name; the `%_stage` assertions. |
| **B6** clean QCEW | `dd_clean/bls/_qcew.py`; `dd_clean/tests/test_clean_qcew.py` | Same for `QcewTable` and `table("data", "bls.qcew", ...)`. |
| **B7** clean shared | `dd_clean/__init__.py`, `dd_clean/bls/__init__.py`, `dd_clean/cli.py`, `dd_clean/_lake.py`; `dd_clean/tests/conftest.py`, `test_clean_cli.py`, `test_clean_lake.py` | Package docstring (`<source>.data` from `<source>.raw`) to the new layout; exports (no `BLS_DATA`); `build` dispatch on the dotted literals and its help; describe help; conftest seeds through the new `bls_table`. |
| **B8-B12** docs | the same file sets as A8-A12 (B12 also owns `docs/dev/ARCHITECTURE.md`'s mermaid subgraphs and `docs/CLAUDE.md:22-23`, whose "HMDA lives under ffiec/ although its schema is lake.hmda" caveat is now false and is deleted, and whose `dev/` paragraph spells the old `lake.<producer>.raw` -> `lake.<producer>.data` overview; `ARCHITECTURE.md` also gains a link to this plan in its list of dev files) | Every path per 3.2; cache layout per 3.4; CLI tokens; migration list (`README.md:30-36`); the rebuild runbook of section 6 goes into `README.md` (short form) and `packages/dd_scrape/README.md`. |
| **B-gate** last | none of its own | Gate + greps: (1) `git grep -nE "bls\.raw\|bls\.data\|hmda\.raw\|BLS_RAW\|BLS_DATA\|oews_national\|oews_geo\|ces_monthly\|ces_annual\|qcew_quarterly\|qcew_annual\|bls_[0-9]{8}T\|hmda_[0-9]{8}T\|bls_TIMESTAMP\|hmda_TIMESTAMP\|dd-scrape hmda\|dd_scrape\.hmda\|dd_scrape import hmda\|<(source\|producer)>\.(raw\|data)\|(bls\|hmda)_<\|lake\.<schema>\.<table>" -- . ':!docs/dev/lineage-and-schema-refactor-plan.md'` is empty but for the stage temp-table names (`oews_national_stage` and the like); (2) `git grep -nE "parent_schema\b\|duckdb_tables\(\)" -- 'packages/*.py'` hits only `duckdata/__init__.py`, its test, `packages/incubate/tests/test_incubate_end_to_end.py`, and the `dd_clean` tests' `duckdb_tables() where table_name like '%_stage'` temp-table assertions. Then `git grep -nE "cast\(\|\bAny\b\|type: ignore" -- 'packages/*/src/*'` shows nothing new. Commit. |

Sequencing: B0, then B1-B12 in parallel, then B-gate. B3's `git mv` touches only its own
directory. B1 and B3 meet at one import (`from dd_scrape import bls, ffiec`), fixed by this plan.

## 6. Full rebuild runbook

Run from the repo root (`/home/cd/gitrepos/duckdata`; the lake path and `.cache` are
cwd-relative) on the committed Stage B tree. Never run Python with `-O` (the checks are
`assert`s). Disk needed: about 30 GB cache + 35 GB lake (270 GB free). RAM: 31 GB.

### 6.1 Serial preamble (one process, before any agent starts)

```
just clean-slate                      # rm -rf .cache/ duckdata/ : cache, lake, catalog and migration state
uv run incubate init
uv run incubate migrate               # V1..V9
mkdir -p .cache                       # home of the lock files below
```

`duckdata/incubator.duckdb` is exclusively locked while `incubate` runs: finish this before
starting anything else, and do not run `incubate` again during the rebuild.

### 6.2 One agent per dataset, in parallel

Each agent runs its commands in order, in the foreground, and nothing else writes its tables.

| Dataset | Commands | Volume | Duration |
|---|---|---|---|
| **oews** | `flock .cache/download.bls.gov.lock uv run dd-scrape bls fetch --db oe` then `uv run dd-clean bls build oews.national oews.geo` | 11 time.series files (about 125 MB gz) + 15 workbooks 2011-2025 (1.13 GB of zips) | fetch about 5 min, build about 30 s |
| **ces** | `flock .cache/download.bls.gov.lock uv run dd-scrape bls fetch --db ce` then `uv run dd-clean bls build ces.monthly ces.annual` | 8 files, 57 MB gz; `ce.data.0.AllCESSeries` is the whole history (1939 on) | fetch about 30 s (plus lock wait), build about 1 min |
| **sae** | `flock .cache/download.bls.gov.lock uv run dd-scrape bls fetch --db sm` (no clean build exists) | 10 files, 58 MB gz; `sm.data.1.AllData` is the whole history | about 30 s (plus lock wait) |
| **qcew** | `uv run dd-scrape bls fetch --db qcew` then `flock .cache/heavy.lock uv run dd-clean bls build qcew.quarterly qcew.annual` | 5 titles + 36 annual + 37 quarterly files, 1990-2026; about 11 GB down, 15 GB cache, 15.8 GB raw parquet, 5.8 GB data | fetch about 31 min, build 3-4 min (peak about 7.8 GB RSS) |
| **hmda** | `flock .cache/heavy.lock uv run dd-scrape ffiec hmda fetch` (no clean build exists) | 32 zips (snapshot + dynamic, 2018-2025, TS and LAR); 15.4 GB down, 14 GB cache, 14 GB lake | about 30 min (peak 4.3 GB RSS per 13.5M-row LAR; the 26M-row 2020/2021 files are larger, unmeasured) |

Full history needs no flag: the BLS `All*` files and the yearly QCEW/HMDA/OEWS file lists are the
whole history, and on an empty lake every file is "never sunk". Do not pass `--force`. Wall
clock for the whole rebuild: about 35-40 minutes.

### 6.3 Concurrency: what was tested, and the rules

*Verified* with five concurrent writer processes on one scratch DuckLake over SQLite:

- Writers of **different tables** almost never fail, but can. Three processes (3 x 40 commits,
  one holding a long transaction) saw no error; five processes on the nested layout (four CTAS
  writers in `raw.bls.oews`, `raw.bls.ces`, `raw.ffiec.hmda`, `data.bls.ces` and one partition
  delete + insert in `raw.bls.qcew`) lost 4 of 140 commits in one run and 1 of 140 in the next:
  `TransactionException: Failed to commit DuckLake transaction. Exceeded the maximum retry count
  of 10 set by the ducklake_max_retry_count setting ... Failed to append: database is locked`.
  With `set ducklake_max_retry_count = 100` the same test lost 0 of 140. `open_lake` therefore
  sets it on every connection (B0). The rebuild commits far less often than the test, so a hit
  is unlikely; rule 5 is the backstop.
- Writers of the **same table** conflict even on different `filename` partitions: the loser's
  commit raises `duckdb.TransactionException: ... Transaction conflict - attempting to insert
  into table ... another transaction has deleted from it`, with nothing written (about half of
  all commits lost with three writers).

Rules:

1. **One writer process per table.** One agent per dataset satisfies it, because no table is
   shared between datasets. Never split one dataset across processes: not HMDA snapshot and
   dynamic (both write `lar` and `ts`), not QCEW by year, not OEWS time.series and workbooks.
2. **A dataset's build starts only after its own fetch has exited 0** (the build reads its raw
   tables; CES `one_vintage` also needs both CES tables built in one invocation).
3. **One process per BLS host.** `download.bls.gov` serves the oe, ce and sm time.series files
   and Akamai fronts it: the three fetches take `.cache/download.bls.gov.lock` and run one after
   another (about 7 minutes in total; order does not matter). QCEW's data zips come from
   `data.bls.gov` and HMDA's from `files.ffiec.cfpb.gov`, so they run freely alongside.
   `www.bls.gov` is shared and deliberately not locked: the OEWS fetch reads its tables page and
   the 15 workbook zips (1.13 GB) there, while the QCEW fetch makes about 11 small requests to it
   (the index page, five title GETs, five HEADs) in its first seconds. That overlap is accepted. Each
   process already waits 1 s before every request and retries 408/429/5xx with backoff (5 tries,
   up to 120 s); a final 403 or 429 is not retried.
4. **Memory.** `.cache/heavy.lock` keeps the two big-memory steps (HMDA's sink, QCEW's build)
   from overlapping. In practice the QCEW build queues for a minute or two behind the end of the
   HMDA fetch.
5. **Retry.** A failed file (network, zip, lake conflict, or the `Failed to commit DuckLake
   transaction ... database is locked` error of the first bullet above) is logged and skipped and
   the command exits 1. On a non-zero exit, rerun the *same* command, after waiting 30 s, then 60 s, then
   120 s; a rerun fetches only what the lake lacks (files already sunk answer `unchanged` after
   one HEAD) and a build rerun is idempotent. After the third failed rerun, stop and report the
   stderr; do not use `--force`, do not delete anything, do not touch another dataset's tables.
   A 403 means the User-Agent contact was rejected or the host is throttling: stop and report
   rather than retry (`DD_SCRAPE_CONTACT` sets the contact).
6. `download.bls.gov` ignores `Range`: a broken download restarts that file. A QCEW or SAE
   release landing mid-run is harmless (each file is replaced whole). A Sunday 10:00-12:00 UTC
   run can straddle HMDA's weekly dynamic rebuild; a rerun fixes it.
7. Agents only read with `open_lake()` (read-only attach) when verifying; no ad hoc writes.

### 6.4 Verification (each agent, after its last command exits 0)

Run with `uv run python` from the repo root. `show()` prints inside DuckDB, so no pytz is needed.
`T0` is the instant the preamble started (UTC).

```python
from duckdata import open_lake, table, tables

with open_lake() as con:
    for layer, dataset in [("raw", "bls.oews"), ("data", "bls.oews")]:   # this agent's schemas
        for name in tables(con, layer, dataset):
            con.sql(f"""
                select '{layer}.{dataset}.{name}' as tbl, count(*) as n,
                    count(*) filter (where dd_effective_date is null or dd_as_at_date is null
                                     or dd_sourced_at is null) as null_stamps,
                    min(dd_effective_date) as eff_min, max(dd_effective_date) as eff_max,
                    min(dd_as_at_date) as as_at_min, max(dd_as_at_date) as as_at_max,
                    min(dd_sourced_at) as src_min, max(dd_sourced_at) as src_max,
                    count(*) filter (where dd_effective_date
                                     <> (dd_as_at_date at time zone 'UTC')::date) as eff_not_as_at,
                    count(*) filter (where day(dd_effective_date) <> 1) as eff_not_day_1,
                    count(*) filter (where dd_as_at_date > dd_sourced_at) as as_at_after_sourced
                from {table(layer, dataset, name)}
            """).show(max_width=250)
```

Must hold for every table of every dataset: `n > 0`; `null_stamps = 0`;
`as_at_after_sourced = 0`; `eff_not_as_at = 0` on a no-period table (mapping tables, `series`,
`release`, QCEW titles) and `eff_not_day_1 = 0` on every other table (the two columns are
meaningless the other way round); `src_min >= T0` and `src_max <= now`; `as_at_min >= 2014-01-01`;
within one dataset's raw schema `src_min = src_max` unless a rerun was needed (then at most one
value per attempt).

Per dataset (counts are as of 2026-11-10; "at least" where the source grows with each release):

| Dataset | Tables | Row counts | Effective-date expectations |
|---|---|---|---|
| oews | raw: 26 (11 time.series + `oesm11all`..`oesm25all`); data: 2 | `series` and `data_1_alldata` 6,023,970 each; the 15 workbooks sum to 6,196,391; `national` 2011 = 89,979, 2012 = 178,332; `geo` 2011 = 249,410; data tables hold `year` 2011..2025 | `data_1_alldata`: all `2026-04-01`; `oesm<YY>all`: one value, April 1 of 20YY + 1; `national`/`geo`: `select count(*) from ... where dd_effective_date <> make_date(year + 1, 4, 1)` = 0; `release`: one row, `May 2025` |
| ces | raw: 8; data: 2 | `data_0_allcesseries` at least 8,404,025; `series` at least 22,049; `monthly` at least 808,868; `annual` at least 33,152 | data table: `1939-02-01` .. the month after the latest reference month; `monthly`: `dd_effective_date <> "date" + interval 1 month` = 0; `annual`: `<> make_date(year + 1, 1, 1)` = 0; one distinct `dd_as_at_date` in `monthly` and `annual` together |
| sae | raw: 10 | `data_1_alldata` at least 9,943,746; `series` at least 22,927 | data table: `1939-02-01` .. the month after the latest reference month; `count(*) where period = 'M13' and dd_effective_date <> make_date(year + 1, 1, 1)` = 0 |
| qcew | raw: 7; data: 2 | `qtrly_singlefile` at least 405,363,915 in 37 `filename` partitions; `annual_singlefile` 100,008,232 in 36; titles 4,649 / 2,678 / 8 / 10 / 56 (area, industry, ownership, size, agglevel); `quarterly` about 395,899,607; `annual` 100,008,232 | raw quarterly: `1990-08-01` .. `2026-08-01`, and `select distinct qtr, month(dd_effective_date), year(dd_effective_date) - year` returns exactly `(1, 8, 0)`, `(2, 12, 0)`, `(3, 3, 1)`, `(4, 6, 1)`; raw and data annual: `<> make_date(year + 1, 6, 1)` = 0; per `filename`: one `dd_as_at_date` (`min = max`) |
| hmda | raw: 2 | `lar`: 16 partitions, snapshot 137,678,531 + dynamic at least 138,216,858; `ts`: 16 partitions, 39,262 + at least 39,551 | `2019-03-01` .. `2026-03-01`; `count(*) where dd_effective_date <> make_date(activity_year + 1, 3, 1)` = 0 (cast `activity_year` if it is text); per `filename`: `min = max` for each of the three stamps |

Partition count check (QCEW, HMDA):
`select filename, count(*), min(dd_as_at_date) = max(dd_as_at_date) from <table> group by all order by all`.

Cache check, per dataset: `ls .cache/raw/<source>/<dataset>/` shows one stamp directory per
attempt, its name equal to that attempt's `dd_sourced_at`, each file's suffix equal to its
table's (or partition's) `dd_as_at_date`.

Final, once all five agents are done (one process): the row totals above in one report, and
`uv run dd-clean bls describe oe.area oe.series oe.data.1.AllData ce.series ce.data.0.AllCESSeries
qcew.qtrly_singlefile qcew.annual_singlefile qcew.area_titles qcew.industry_titles qcew.ownership_titles`,
which verifies the exact schema, lineage columns included, of the raw tables dd_clean reads
(`describe` takes no other name: not the year-bearing QCEW file names, `qcew.size_titles`,
`qcew.agglevel_titles`, the SAE files or the `oe.oesm<YY>all` workbooks; those tables are covered
by the per-table lineage query above).

## 7. Open questions (the user's call; defaults are what this plan implements)

1. **What "effective" means.** Default (1.3): the first day of the month the source schedules the
   datapoint's first release in, by one fixed rule per dataset (CES October 2026 -> `2026-11-01`;
   OEWS May 2025 -> `2026-04-01`; QCEW 2026 Q1 -> `2026-08-01`; HMDA 2025 -> `2026-03-01`). The
   alternative is the reference period itself (`2026-10-01`, `2025-05-01`, `2026-01-01`,
   `2025-01-01`), which only restates the period columns. Please confirm before Stage A starts:
   switching later means editing `effective_date`, the checks and the docs again. Within the
   default, two rules are judgement calls: OEWS April (BLS says "late March or early April";
   `oe.txt` says "normally in March") and HMDA March 1 (the filing deadline; the public snapshot
   follows months later).
2. **Rows with no period** (code lists, series catalogues, QCEW titles): default is the UTC date
   of the file's own last-modified, so it moves whenever the source re-uploads the file.
3. **`dd_as_at_date` is a timestamp.** The name follows your "as-at-date"; the type must be
   `timestamptz` for change detection. Rename to `dd_as_at` if a `_date` column that is not a date
   bothers you.
4. **Source name and CLI for HMDA.** Default: source `ffiec` (matching `docs/sourcing/ffiec`),
   so `lake.raw.ffiec.hmda.*` and `dd-scrape ffiec hmda ...`. Say so if you would rather `cfpb`.
5. **Vocabulary at the CLI.** Default keeps BLS's own codes where they name BLS things
   (`--db oe|ce|sm|qcew`, file names `oe.series`) and uses dataset names where they name ours
   (`dd-clean bls build oews.national`). Say so if `--db` should take `oews|ces|sae|qcew` instead.
