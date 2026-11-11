# OEWS extraction plan (`packages/dd_scrape`)

> **Note (2026-11-06):** the implementation was simplified after this plan was written: `inspect`, `parse_series_id`, the `series_id` layouts and `check_invariants` are gone, the data checks are reduced to the schema and null tokens, and the CLI is now `dd-scrape bls discover|fetch`. See `packages/dd_scrape/README.md` for current behaviour.

> **Note (2026-11-10):** sections 1 to 7 cover the `time.series` pull, which holds **May 2025 only**. History was
> deferred here as "phase 2". Section 8 is that phase, built on 2026-11-10: the May 2011 to May 2025 all-data
> workbooks, one raw table per file.

> **Note (2026-11-11):** the schema hierarchy refactor ([plan](lineage-and-schema-refactor-plan.md)) moved the
> raw tables to `lake.raw.bls.oews.<table>` (no `oe` prefix: the schema carries it) and the cache to
> `.cache/raw/bls/oews/<run stamp>/<name>_<Last-Modified stamp>.gz`. Section 8 uses the new names; sections 1 to 7
> keep the parquet and cache paths of the original design, which was never the lake layout.

Decisions drawn from the four scout docs in `docs/` (checked 2026-11-03, release `2025A01`, i.e. May 2025).

## 1. Source: the time.series flat files at `download.bls.gov/pub/time.series/oe/`

| Source | Coverage | Cost to pull everything | Verdict |
|---|---|---|---|
| API v2 (`api.bls.gov/publicAPI/v2`) | 2025 A01 only | 6,023,970 series. No key: 25 per query and 25 queries/day, about 241k queries, about 26 years. With a key: about 241 days. No discovery endpoint | **No.** At most a spot-check |
| **time.series flat files** | 2025 A01, every series plus all mapping tables | One GET per file, about 1.6 GB in total, a few minutes | **Yes (phase 1)** |
| `www.bls.gov/oes/special-requests/oesmYY*.zip` | May 1997-2025 history, as xlsx/xls | about 1.5 GB of spreadsheets, wide format, schema drift | **Phase 2, built: section 8** (2011-2025; 1997-2010 out of scope) |

The README asks for "all available timeseries" and for a package that "enumerates series". The OE time.series
database fits that exactly, and the flat files are the only bulk route into it. The API serves the same
single-year database and cannot enumerate it. The historical zips are a different product: wide spreadsheet
cross-sections with no series_id, sentinels `* ** # ~`, and different headers each year. They need xlsx/xls parsing
and their own schema work, so they were left for later (section 8; they stay in `_oews.py`, not a separate module).

## 2. What `<series-identifier>` means

There are 6,023,970 distinct `series_id`s (M 3,370,879 / N 2,017,155 / S 635,936), and each has exactly one observation.
Writing one parquet per id would create 6.02M files of about 2 KB each (a 1-row zstd parquet is 1,957 B). That is
about 12 GB and 6M inodes to hold about 24 MB of data, which is absurd.

**Decision: `<series-identifier>` is the BLS time.series file identifier.** Each BLS tabular file becomes exactly one
parquet with the same stem: `raw/oe.series.parquet`, `raw/oe.data.1.AllData.parquet`, `raw/oe.area.parquet`, and so on.
`series_id` stays a column (stripped to its 25 characters), so every series can be filtered with a single
predicate. The mapping files are part of "all OEWS data" and are included.

| Kind | Files | Default `fetch` |
|---|---|---|
| data | `oe.data.1.AllData`, `oe.data.0.Current` (any `oe.data.*` name, recognised by pattern, not listed in code) | AllData only (`OE.all_data`). By BLS convention, `0.Current` is a subset of `1.AllData`, and today the two are byte-identical (331,509,758 B). Pass `oe.data.0.Current` by name to fetch it too |
| series | `oe.series` (1.26 GB, 15 cols) | yes |
| mappings | `oe.area, oe.areatype, oe.datatype, oe.footnote, oe.industry, oe.occupation, oe.release, oe.seasonal, oe.sector` | yes |
| docs | `oe.txt`, `oe.contacts` | no. These are prose, not tables. `discover` lists them |
| unknown | anything else that appears in the listing | `discover` flags it, and `fetch` refuses it because there is no schema for it (a new `oe.data.*` file is `data`, not `unknown`) |

## 3. Schemas (`schemas.OE_SCHEMAS: Final[dict[OeTable, pl.Schema]]` for the fixed tables, `DATA_SCHEMA` for `oe.data.*`, enforced exactly)

Read rules for every file: `separator="\t"`, `infer_schema=False` (everything is read as String),
`with_column_names=lambda cs: [c.strip() for c in cs]`, `empty_string_is_null=False`, `truncate_ragged_lines=False`,
and `quote_char=None`. **The one exception is `oe.occupation`**, which keeps `quote_char='"'` because 6 descriptions are
RFC-4180 quoted. Then one `with_columns` pass does the following:

1. Every column gets `.str.strip_chars()`. This trims `series_id` (padded to 30) and `value` (left-padded to 12), and is a verified no-op on every other column.
2. Nullable columns map their single null token to null (see the table below). No other column can become null.
3. Integer columns get a strict `.cast(...)`. `selectable` gets `.replace_strict({"T": True, "F": False}, return_dtype=pl.Boolean)`.
4. `value` gets a strict `.cast(pl.Float64)`. Any token we have not seen before raises an error and is never silently nulled.
5. `select(SCHEMAS[name].names())`, then assert that `collect_schema() == SCHEMAS[name]` before sinking.

| File | Schema (all String unless typed) |
|---|---|
| `oe.data.*` | `series_id, year: Int16, period, value: Float64?, footnote_codes?` |
| `oe.series` | `series_id, seasonal, areatype_code, industry_code, occupation_code, datatype_code, state_code, area_code, sector_code, series_title, footnote_codes?, begin_year: Int16, begin_period, end_year: Int16, end_period` |
| `oe.area` | `state_code, area_code, areatype_code, area_name` |
| `oe.industry` | `industry_code, industry_name, display_level: Int8, selectable: Boolean, sort_sequence: Int16` |
| `oe.occupation` | `occupation_code, occupation_name, occupation_description, display_level: Int8, selectable: Boolean, sort_sequence: Int16` |
| `oe.areatype` / `oe.datatype` / `oe.sector` | `<x>_code, <x>_name` |
| `oe.footnote` / `oe.seasonal` | `footnote_code, footnote_text` / `seasonal_code, seasonal_text` |
| `oe.release` | `release_date` (for example `2025A01`), `description` |

**The only nullable columns (`?`) are these three:**

| Column | Null token | Meaning | Count today |
|---|---|---|---:|
| `oe.data.*.value` | `-` | Suppressed. `footnote_codes` says why: 4 = hourly/annual only, 5 = top-coded, 8 = not released | 191,336 |
| `oe.data.*.footnote_codes` | `""` | No footnote | 5,832,634 |
| `oe.series.footnote_codes` | `""` | No series note (codes 1/2/3 when present) | n/a |

All codes stay String, because they have leading zeros and `industry_code` also contains values like `11--12`. `period` and the
footnote codes also stay String, documented by Literal types (`Period = Literal["A01"]`, `DataFootnote = Literal["4","5","8"]`, `SeriesFootnote`) and enforced by the invariants below,
and never use `pl.Enum`, because a new code must not break the read. `occupation_description` is `""` for the 274 aggregate
rows, not null, because the source field is genuinely empty. The raw layer adds no derived columns; decomposition belongs to later layers.

**Post-write invariants**, checked with a cheap `scan_parquet` on the written file. Any failure raises and deletes the output.
- `null_count() == 0` for every column not in `NULLABLE[name]`.
- For `oe.data.*`: `value.is_null() == footnote_codes.is_in(["4","5","8"])` on every row, and `period` is in `PERIODS`.
- For `oe.series`: `begin_period`/`end_period` are in `PERIODS`, and `footnote_codes` is null or in `SERIES_FOOTNOTES` (1/2/3).
- For `oe.series`: `"OE" + seasonal + areatype + area + industry + occupation + datatype == series_id` on every row, and every id is 25 characters.

## 4. Download design

- **HTTP client: `niquests`** (originally stdlib `http.client.HTTPSConnection`; pyrefly types `urllib.request.urlopen(...)`
  as `Any`, which breaks the zero-Any rule). One module-level `niquests.Session`, `stream=True`, `allow_redirects=False`;
  the body is read undecoded with `Response.iter_raw` and inflated by `zlib` so the completeness checks see wire bytes.
  Remote paths are `PurePosixPath`s under `REMOTE_ROOT = /pub/time.series`; the URL string is built from them.
  Logging is `loguru` (configured once in the CLI launcher).
- **Politeness.** Every request sends `User-Agent: dd-scrape/<importlib.metadata.version> ($DD_SCRAPE_CONTACT, default cd@mallard.fish)`. Generic UAs get a 403 from Akamai.
  Requests are sequential: one connection per request and one file at a time, with `time.sleep(1.0)` between requests. We also send `Accept-Encoding: identity`.
- **Discovery.** `discover()` GETs the directory index (an IIS `<pre>` listing) and parses each entry with the regex
  `(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(\d+)\s+<A HREF="[^"]+">([^<]+)</A>`. It returns
  `list[ListingEntry]`, where `ListingEntry(NamedTuple)` has `name: str, size: int, modified: datetime, kind: FileKind`, and
  `FileKind = Literal["table", "data", "doc", "unknown"]`. Names are narrowed with `bls.is_table(name, db) -> TypeIs[T | DataFile]`
  (a fixed table in `db.schemas`, or a `<prefix>.data.*` name by pattern) and need no cast.
- **Conditional fetch.** A sidecar file `<cache>/<name>.meta.json` is a `CacheMeta(TypedDict, closed=True)` with
  `url, last_modified, content_length, fetched_at`. The next request sends `If-Modified-Since`, and a `304` means skip. We do not use
  ETag, because one ETag value is shared by every file. We do not use Range, because the server ignores it and resume is impossible.
  *(Superseded 2026-11-08: no sidecars and no conditional GET; `fetch` compares a HEAD's `Last-Modified` with the lake's
  `dd_as_at_date` for the table. See `ces-extraction-plan.md` §6.)*
- **Streaming.** We copy the response with `shutil.copyfileobj(resp, fh, 1 << 20)` into `<cache>/<name>.part`, check the byte count against
  `Content-Length`, and then `os.replace` it to `<cache>/<name>`. The cache dir defaults to `.cache/bls/oe/`. It is untrusted data
  that only polars ever reads, and nothing is executed from it.
- **Retries (tenacity).** We use `@retry(stop=stop_after_attempt(5), wait=wait_exponential_jitter(initial=5, max=300),
  retry=retry_if_exception_type(TransientError), reraise=True)` around one whole-file attempt.
  `TransientError` covers 429, 5xx, a short body, and niquests' `ConnectionError`, `Timeout` and `ChunkedEncodingError`. **A 403 or 404 raises
  `PermanentError` right away**, because a 403 is a UA or policy block and retrying it risks getting the client banned. The socket timeout is 120 s.
- **Convert.** We run `scan_csv` and then `sink_parquet(<out>/<name>.parquet.part, compression="zstd", metadata={source_url, last_modified,
  release})`, check the invariants, and then `os.replace`. Streaming keeps the 1.26 GB `oe.series` at about 2.3 GB peak RSS and about 1 s, provided nulling is elementwise (`pl.when(e != token).then(e)`): `Expr.replace` becomes a column-buffering node and peak RSS then grows with row count.
  Conversion always re-runs because it is cheap, which keeps raw/ consistent with the cache.
- **Result types.** `FetchResult(NamedTuple)` has `name: OeTable, status: Literal["downloaded", "not_modified"], bytes: int, rows: int, parquet: Path`.
  *(Now `status: Literal["downloaded", "unchanged"]` and a lake `table` instead of `parquet`.)*

## 5. Module layout (dense)

```
packages/dd_scrape/
  pyproject.toml
  src/dd_scrape/
    __init__.py   # re-exports the public API; def main() -> None: app()
    oews.py       # every type and constant (OeTable/OeDoc Literals, SCHEMAS, NULLABLE, SERIES_ID_LAYOUT,
                  #   ListingEntry/SeriesId/FetchResult NamedTuples, CacheMeta TypedDict, errors) plus
                  #   parse_listing, discover, download, convert, fetch, parse_series_id
    cli.py        # cyclopts App with the commands discover, fetch and inspect
  tests/test_oews.py
```

- `SERIES_ID_LAYOUT: Final[dict[SeriesIdField, slice]]` drives both `parse_series_id(s: str) -> SeriesId` (a NamedTuple:
  survey, seasonal, areatype_code, area_code, industry_code, occupation_code, datatype_code) and the polars invariant on `oe.series`.
- CLI (`uv run dd-scrape ...`):
  - `discover`: prints a table with name, kind, size and modified date.
  - `fetch [NAMES ...] --out raw --cache .cache/bls/oe --force`: with no names it fetches the default set from section 2. A cyclopts validator accepts a fixed table or an `oe.data.*` name (a misspelt data file is a 404 at fetch time), and `--force` drops the sidecar so the file is downloaded again.
  - `inspect SERIES_ID --raw raw`: decodes the id offline. If `raw/` exists, it also prints the matching rows from `oe.series` and `oe.data.1.AllData` and the mapping names.
- Python 3.15 typing: `type` aliases, `TypeIs`, `Final`, closed TypedDicts, `ReadOnly` where it helps. No enums and no dataclasses.

## 6. Dependencies

- `packages/dd_scrape/pyproject.toml`: `dependencies = ["polars>=2.1.0", "cyclopts>=5.3.3", "tenacity>=9"]`, added with
  `uv add --package dd-scrape polars cyclopts tenacity`, and `requires-python = ">=3.15"`.
- Root `pyproject.toml`: add `"dd-scrape"` to the dependencies plus `[tool.uv.sources] dd-scrape = { workspace = true }`, so that
  `uv run dd-scrape` works from the root. Bump `requires-python` to `">=3.15"`. Set `[tool.pyrefly] preset = "strict"`.
  Configure ruff with `target-version = "py315"` and a lint selection that includes `ANN` (with ANN401 on) and `UP`.
- `.gitignore`: add `raw/`, `.cache/`, `.venv/` and `__pycache__/`.

## 7. Verification

1. Run `uv run pyrefly check` and expect 0 errors. Then run `rg -n "cast\(|\bAny\b|type: ignore" packages/` and expect no output.
2. Run `uv run ruff check` and `uv run ruff format --check`.
3. Run `uv run pytest packages/dd_scrape`. The fixtures are inline strings written to `tmp_path`:
   - `parse_series_id("OEUM001018000000000000001")` returns the expected fields. A wrong length or prefix raises.
   - `parse_listing` reads a captured index snippet (14 entries) into the expected names, sizes and kinds.
   - `convert` on a 4-row padded CRLF `oe.data` fixture (with one `-` and footnote `5`, one empty footnote) produces exactly
     `SCHEMAS["oe.data.1.AllData"]` with value null only on the `-` row. A fixture with `value="x"` raises.
   - `convert` on a 2-row `oe.series` fixture passes the id-reconstruction invariant, and a tampered id raises.
   - `convert` on an `oe.occupation` fixture with a quoted `""` description and an empty description gives `""`, not null.
4. Smoke test: `uv run dd-scrape discover`, then `uv run dd-scrape fetch oe.release` (44 B), then
   `fetch oe.release` again, which should report `not_modified` (now `unchanged`). Then do the full `uv run dd-scrape fetch` and check the row counts:
   series and data have 6,023,970 rows, and occupation 1,104, industry 444 and area 583.

## Risks / open items

- "All OEWS data" was meant to include history. Section 8 plans May 2011 to May 2025; 1997 to 2010 stays open.
- BLS may change the listing HTML, the padding, or the tokens. The strict casts and the exact schema check fail loudly when that happens, and they never null silently.
- Rate limiting or Akamai blocks. We stay sequential with a 1 s gap, send a contact UA, and fail fast on 403.

## 8. Phase 2: history from the all-data workbooks (planned and implemented 2026-11-10)

Built as planned in `_oews.py`, with the differences from the plan marked **As built** below.

Source facts (URLs, sizes, sheets, header and value drift by year, HTTP behaviour) are in the
[sourcing file](../sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md), section "History". All of it was
probed on 2026-11-10: every zip downloaded, every data sheet read whole.

### 8.1 Scope

| Years | Source | Decision |
|---|---|---|
| May 2011 to May 2025 | 15 zips `www.bls.gov/oes/special-requests/oesm{YY}all.zip`, one `.xlsx` each, 1.13 GB, 6,196,391 rows | **In.** One raw table per file |
| 1997 to 2010 | 64 per-level zips, 190 legacy `.xls` members, no all-data file | **Out for now.** One table per file would be about 140 more tables with level-specific columns, title rows before the header in the early years, SIC and pre-SOC codes, and two zips that fail their CRC. It needs its own design (probably one table per level, as QCEW did per file kind) and a decision on whether pre-2011 estimates are wanted at all |
| May 2025 from `time.series` | The existing 11 `time.series` tables of `lake.raw.bls.oews` | **Kept unchanged.** It is the only source of `series_id`, footnote codes and the lookup tables. The clean build reads the workbook for 2025 as for every other year (decided in `dd_clean`, see 8.7) |

### 8.2 One table per file

| | |
|---|---|
| File name (CLI, logs, cache) | `oe.oesm{YY}all`: `oe.` plus the zip's name without `.zip`, as QCEW names `qcew.2024_qtrly_singlefile` |
| URL | `https://www.bls.gov/oes/special-requests/oesm{YY}all.zip` |
| Lake table | `bls_table(name)`: `lake.raw.bls.oews.oesm11all` ... `lake.raw.bls.oews.oesm25all` |
| Sink | `create or replace table ... as`, whole table in one transaction, row count checked, like every other `lake.raw.bls.oews` table |
| Migration | **None of its own.** `V2__raw_bls_oews.sql` creates the schema `lake.raw.bls.oews` and nothing else: tables written by `create or replace` are not declared (only the partitioned QCEW and HMDA tables are, in V5 and V6). The next free number is **V10**; it is for `dd_clean` if a `lake.data.bls.oews` table changes |

Why this holds up: 15 tables now and one more per year, each replaced whole, each with the columns its own year
published. The alternative QCEW took (one declared table partitioned by `filename`) pays off at 78 files with two
schemas; here it would force a 32-column superset with nulls for columns a year never had, and a migration, to save
a 15-way `union all by name` that `dd_clean` generates from the table list anyway.

### 8.3 Table schema

Every column is `String` (varchar), nullable, followed by the three lineage columns (`dd_effective_date`,
`dd_as_at_date`, `dd_sourced_at`, all `not null`; see 8.5). Names are the workbook's header
normalised: stripped, lowercased, space -> `_`, then four renames (`group` -> `o_group`, `loc_q` -> `loc_quotient`,
`pct_tot` -> `pct_total`, `jobs_1000_orig` -> `jobs_1000`). The canonical order is the 2021+ header:

```
area, area_title, area_type, prim_state, naics, naics_title, i_group, own_code, occ_code, occ_title, o_group,
tot_emp, emp_prse, jobs_1000, loc_quotient, pct_total, pct_rpt, h_mean, a_mean, mean_prse,
h_pct10, h_pct25, h_median, h_pct75, h_pct90, a_pct10, a_pct25, a_median, a_pct75, a_pct90, annual, hourly
```

| Years | Columns | Missing from the canonical 32 |
|---|---:|---|
| 2011-2016 | 29 | `prim_state`, `i_group`, `pct_rpt` |
| 2017-2019 | 30 | `prim_state`, `pct_rpt` |
| 2020 | 31 | `pct_rpt` |
| 2021 on | 32 | none |

The sink requires the normalised header to equal the canonical list minus that year's missing columns, in order,
and fails otherwise. A year after 2025 is expected to have all 32, so a new release needs no code change unless BLS
changes the header, and then it fails loudly.

Cell rules, the same for every column: strip whitespace; an empty result is null; everything else is kept verbatim.
So the sentinels `*`, `**`, `#`, `~` stay, `annual` / `hourly` stay `1` or `TRUE`, `o_group` stays `detail` or
`detailed`, and the three spellings of "unset" (space, empty, missing) all become null. No casts in raw: a measure
column cannot be numeric without losing its sentinels, and decoding them is the clean build's job. No `year`
column: the workbook has none, and the table name carries it.

### 8.4 Reading the workbook

`polars.read_excel(<xlsx bytes>, sheet_id=1, engine="calamine", infer_schema_length=0)`: first sheet by position,
every column `String`. New dependency: `fastexcel` (the calamine engine polars uses), added to
`packages/dd_scrape/pyproject.toml`.

**As built:** the sink calls `fastexcel.read_excel(<xlsx bytes>).load_sheet(0, dtypes="string").to_polars()`
directly. It is the call `polars.read_excel` makes when pyarrow is absent; when pyarrow is importable polars takes
an eager pyarrow path instead, and `dd-scrape` does not depend on pyarrow (its tests block the import). Calling
`fastexcel` gives one code path either way, with the same frame, time and memory (checked on the 2011 and 2025
workbooks: identical row hashes). Unlike `polars.read_excel` it does not drop wholly empty rows; none of the
workbooks checked has one. Measured: about 7.5 s and 1.1 GB peak RSS per workbook, flat across several
workbooks in one process, and below the 3.9 GB the existing `oe.series` sink peaks at.

Rejected: DuckDB's `read_xlsx(all_varchar = true)` (excel extension). It needs no Python dependency and peaks at
0.2 to 0.3 GB in the same time, but it returns each number as stored in the sheet XML (`6.4000000000000001E-2`
where calamine gives `0.064`), needs the workbook extracted to a real file, and moves the parse out of polars. If
1.1 GB ever matters, it is the fallback: the strings cast to the same doubles.

### 8.5 Download and change detection

- `allow_redirects=False` on both the HEAD and the GET, and any status but 200 is an error: a missing zip is a 301
  to `/oes/home.htm`, which, followed, is a 200 HTML page with a `Last-Modified` of its own.
  `_common.served_modified` follows redirects, so history needs its own HEAD.
- Change detection is the existing rule: HEAD, compare `Last-Modified` for equality with the table's
  `max(dd_as_at_date)`. BLS re-posts all 15 zips at each release, so once a year every table is downloaded and
  replaced again (1.13 GB, about 2 minutes of parsing). Accepted: it is one rule for all of BLS, and it cannot miss
  a correction. Comparing zip member dates over Range requests would avoid the re-pull but adds a second mechanism.
- Lineage (since the lineage refactor, [plan](lineage-and-schema-refactor-plan.md)): `dd_as_at_date` is the zip's
  `Last-Modified`, `dd_sourced_at` the run start, and `dd_effective_date` a constant per workbook taken from the
  file name, April 1 of 20YY + 1 (`oe.oesm24all` -> `2025-04-01`): the first day of the month BLS schedules the
  May release in, whatever day it really came out. The sheet has no year column, so the file name is the
  source's label. Because every zip is re-posted at each release, `dd_as_at_date` reads 2026-05-15 on all 15
  tables: it is an upper bound on when a row last changed, not a revision date.
- The zip is read into memory (at most 80 MB), must hold exactly one `.xlsx` member, and that member's bytes are
  what `store_raw` keeps: `run.dir("bls.oews") / "oe.oesm25all_<stamp>.gz"`. Gzip gains nothing on an `.xlsx` but keeps one cache
  layout. **As built:** it is written at gzip level 0 (stored): level 1 took 2.3 s of an 11 s workbook to save 3%.
- Discovery: `defaults()` appends the history files found in `tables.htm` (regex
  `special-requests/(oesm\d\dall)\.zip`, sorted) to `OE.defaults`, one GET, as `qcew.defaults()` reads its page.
  `OE.defaults` itself stays offline and unchanged, because `dd_clean` reads it. `discover()` lists the history
  files as `data`, sized by one HEAD each.
- A bare `dd-scrape bls fetch` therefore pulls history too: 1.13 GB the first time, 15 HEADs when nothing changed.

### 8.6 Code and tests

All in `packages/dd_scrape/src/dd_scrape/bls/_oews.py` (no new module, no new `Prefix`, no new args class):

- `HISTORY_COLUMNS` (the 32 names), the rename map, and the three first-years (`i_group` 2017, `prim_state` 2020,
  `pct_rpt` 2021).
- `is_history_file(name)` (`oe.oesm<2 digits>all`), `file_schema(name)` (history -> its year's all-String schema,
  else `_common.file_schema(OE, name)`), `file_url(name)`.
- `history_modified(name)` (HEAD, no redirects), `download` branching on the kind, `replace_history_table(...)`
  (read, check header, normalise, sink), and `fetch` choosing between it and `replace_raw_table`.
- `bls/__init__.py`: the `oe` case of `fetch` validates with `oews.file_schema(name)`; help text mentions history.

**As built:** the HEAD is `history_head(name)`, returning the size too (for `discover`); `history_files()` is the
`tables.htm` read; `time_series_listing()` is the old `discover`, which now appends the history files to it.
`_common.table_as_at` was split so the lookup (`raw_table_as_at(name)`) can be used for a history table. The
CLI now reads a database's defaults only on a bare fetch, since oe's cost a page read. The test workbooks are
written with `xlsxwriter` (dev dependency). After the refinement pass the shared pieces live in `_common`: `page(url)`
(the retried GET of an index page), `unzipped(name, chunks, suffix)` (the one-member zip read, also QCEW's) and
`sink_table(...)` (the three lineage stamps through `_lineage.stamp`, transaction, count check and `not null` on the
stamps, also under `replace_raw_table`). `history_files()` raises
unless the page links every year from `oesm11all` on with no gap, so a moved or restyled page cannot quietly shrink
a bare fetch to the current release.

Tests in `tests/test_oews.py`, with a tiny workbook built in the test (so `xlsxwriter` or `openpyxl` as a dev
dependency) and zipped in memory:

1. names: `oe.oesm25all` is a history file, `oe.oesm5all`, `oe.oesm25nat` and `oe.oesm25all.zip` are not; URL and table.
2. `defaults()` from a captured `tables.htm` snippet: fixed tables, `oe.data.1.AllData`, then the history files in order.
3. sink of a 2012-style sheet (lowercase, `group`, `pct_tot`, padded cell, ` ` flag, `**`) and a 2025-style one:
   canonical names, all varchar, sentinels kept, blank -> null, lineage columns, replace not append.
4. failures leave the previous table standing: unexpected header, two `.xlsx` members, a 301, an HTML body.
5. `fetch` is `unchanged` on an equal `Last-Modified` and downloads on a different one.

### 8.7 What `dd_clean` has to do afterwards (not part of this pull)

**Done 2026-11-10**: `dd-clean bls build` reads the workbook tables for every year, May 2025 included, with no migration. How each point below was settled is in [oews-clean-schema.md](oews-clean-schema.md).

- Read the `lake.raw.bls.oews.oesm*all` tables with the year taken from the table name, `union all by name`.
- Decode: sentinels to null plus a reason, `annual` / `hourly` to booleans, `detail` -> `detailed`, numbers cast.
- Take names from the workbooks' own title columns: the 2025 lookup tables do not cover older codes.
- From 2017 the row key needs `i_group` and `o_group` as well as `(area, naics, own_code, occ_code)`.
- Pick the 2025 source, and handle `own_code` (2012 codes cross-ownership as `5`; 1,154 nulls in 2016).
