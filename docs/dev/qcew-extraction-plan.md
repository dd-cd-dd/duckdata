# QCEW extraction plan (`packages/dd_scrape`, raw layer only)

Decisions from the QCEW scouting notes (2026-11-07; now
`docs/sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md` and `docs/knowledge-base/bls/qcew/`) and
`qcew-lake-fit.md`, rechecked with Range GETs of 5 zip heads (1990/2001/2026 qtrly, 1990/2025 annual) and every title CSV.
OEWS/CES conventions carry over unless stated. **No oe/ce/sm table may change**; no `dd_clean`, `lake.data` table or migration.
*(Revised 2026-11-08: the QCEW tables are now declared by the migration `incubator/V5__raw_bls_qcew.sql`; §6.)*

## 0. The premise changes: there is no `en` database

`download.bls.gov/pub/time.series/en/` (and `en.series`, `en.txt`) is **404**; neither the listing nor `overview.txt`
names EN, and Wayback's last flat files stop at 2019. QCEW bulk data is now the program's zipped CSVs on
`data.bls.gov`, indexed by `https://www.bls.gov/cew/downloadable-data-files.htm`. **Decision:** a fourth `BlsDatabase`
with prefix **`qcew`** (the user's name; tables `lake.raw.bls.qcew.*`; `en.*` would pose as the dead database), still
one engine with every difference as descriptor data plus a few data-driven generalisations (§3).

## 1. What "all QCEW raw data" is

NAICS-based single files hold every area × ownership × industry × agglvl cell in one CSV per year. A
`<y>_qtrly_singlefile` is the **superset** of that year's `by_area`/`by_industry` zips, the slice API and the ENB
fixed-width files (same rows, verified on area 01001, 2026 Q1). `<y>_annual_singlefile` is a **separate**
published superset (annual averages, `qtr = "A"`). There is no superset across years, so each year is its own BLS
file (and, until §6, its own table). The universe is the index page, read the way an IIS listing is: links matching
`data.bls.gov/cew/data/files/<y>/csv/<y>_{qtrly,annual}_singlefile.zip` (today 37 qtrly 1990-2026 and 36 annual
1990-2025; `2026_annual` arrives with Q4). No year is hard-coded.

| Default `fetch --db qcew` (78 files) | Name → table | Zip bytes | CSV bytes | Rows |
|---|---|---:|---:|---:|
| 37 × `<y>_qtrly_singlefile` (42 cols) | `qcew.2025_qtrly_singlefile` → `qtrly_singlefile` (§6) | 8,798,082,105 | 61,965,695,115 | ~408 M |
| 36 × `<y>_annual_singlefile` (38 cols) | `qcew.2025_annual_singlefile` → `annual_singlefile` (§6) | 2,205,878,693 | 14,454,764,140 | ~101 M |
| `areas/area-titles-csv.csv` | `qcew.area_titles` | | 159,000 | 4,649 |
| `industry/industry-titles.csv` | `qcew.industry_titles` | | 164,248 | 2,678 |
| `ownerships/ownership-titles-csv.csv` | `qcew.ownership_titles` | | 230 | 8 |
| `size/size-titles-csv.csv` | `qcew.size_titles` | | 421 | 10 |
| `aggregation/agg-level-titles-csv.csv` | `qcew.agglevel_titles` | | 2,750 | 56 |
| **Total** | 78 tables | **11.0 GB download** | **76,420,785,904** | **~509 M** |

- Titles are the CSVs the `www.bls.gov/cew/classifications/` pages link (contact UA; `data.bls.gov/cew/doc/titles/`
  copies are stale, and its area file repeats 4,649 rows). Rows = CSV bytes / ~152 B qtrly (sampled 148.8-159.3), / ~142.5 B
  annual (142.3-146.2); exact: `2026_qtrly` 3,050,251, `2025_annual` 3,089,813, `1990_annual` 930,835.
- **The complete set is the default, but it is big:** about 50× `ce.data.0.AllCESSeries`. We estimate 60-75 min
  sequentially, ~13-16 GB of gz-1 run cache, ~10-14 GB of lake parquet, and peak RSS bounded by the largest year
  (2.24 GB CSV, ≤ ~7 GB extrapolated from `oe.series`). This machine has 156 GB free disk and 31 GB RAM, so it is
  feasible. `qcew-lake-fit.md` argues for a 2021+ default on size alone. We don't adopt that: older years are not
  subsets of anything, so leaving them out would make "default = all the data" false. **Size is handled by being
  opt-in instead:** `qcew` is **not** in the default `--db` tuple of `discover` or `fetch`, so `just seed` stays oe/ce/sm.
  A refresh names only the changed years, e.g. `bls fetch qcew.2025_qtrly_singlefile qcew.2026_qtrly_singlefile`.
- **Out of scope** (no schema, so `fetch` refuses them by name; distinct data, for a later round): `<y>_q1_by_size`
  (37 zips, 403 MB CSV, ~1.1 M rows; size classes, Q1 and private only, 47 cols with titles),
  `<y>_{qtrly,annual}_naics10_totals` 1975-1989 (30 zips, 359 MB; totals only, 47 cols), and the SIC tree 1975-2000
  (the `arcsm` precedent). Each later addition is one `data` regex plus one schema. Redundant products (`by_area`,
  `by_industry`, `enb`, `xls`, the API slices) are never fetched.

## 2. Schemas (exact `pl.Schema`; String unless typed; `?` = nullable)

Read `separator=","`, `quote_char='"'` for every qcew file; otherwise unchanged (all String, strip, null-token, strict
cast). CRLF, no BOM, ASCII; data codes always quoted, measures bare; titles mix bare and quoted fields
(`01001,"Autauga County, Alabama"`) but are RFC-4180 valid, and polars reads all 5 exactly.

| File(s) | Schema |
|---|---|
| keys (both data kinds) | `area_fips, own_code, industry_code, agglvl_code, size_code, year: Int16, qtr, disclosure_code?` |
| `qcew.<y>_qtrly_singlefile` (42) | keys + `qtrly_estabs, month1_emplvl, month2_emplvl, month3_emplvl, total_qtrly_wages, taxable_qtrly_wages, qtrly_contributions, avg_wkly_wage` (Int64) + `lq_disclosure_code?` + `lq_<each of the 8>` (Float64) + `oty_disclosure_code?` + `oty_<m>_chg` (Int64), `oty_<m>_pct_chg` (Float64) for each of the 8, interleaved chg/pct_chg |
| `qcew.<y>_annual_singlefile` (38) | keys + `annual_avg_estabs, annual_avg_emplvl, total_annual_wages, taxable_annual_wages, annual_contributions, annual_avg_wkly_wage, avg_annual_pay` (Int64) + `lq_disclosure_code?` + 7 × `lq_` (Float64) + `oty_disclosure_code?` + 7 × `oty_<m>_chg` (Int64) / `_pct_chg` (Float64) |
| `qcew.area_titles` / `industry_titles` | `area_fips, area_title` / `industry_code, industry_title` |
| `qcew.ownership_titles` / `size_titles` / `agglevel_titles` | `own_code, own_title` / `size_code, size_title` / `agglvl_code, agglvl_title` |

Headers verified identical in 1990/2001/2026 (qtrly) and 1990/2025 (annual). Build both from `QCEW_KEYS` plus one
measures tuple per kind with dict unions and loops (no PEP 798), in file column order. Codes and `qtr` (`1`..`4`, `A`)
stay String; Int64 because wages reach 1.4e11 annual (2025 Alabama) and ~3e12 nationally.

**Null contract:** add exactly three entries to the global, by-column-name `NULL_TOKENS`, the smallest data-driven
change: these names occur only in qcew files, so oe/ce/sm reads are untouched and the engine does not change.

| Column | Token | Meaning | Share |
|---|---|---|---|
| `disclosure_code` | `""` | Disclosed (no flag). `N` = not disclosable; `-` (1,109 of 13,476 rows sampled in 1990, 166 of 14,256 in 2001; measures and estabs all `0`, "no such cell") **stays text** | ~40-90% |
| `lq_disclosure_code`, `oty_disclosure_code` | `""` | Same, for the LQ and over-the-year blocks | 2-99% |

This mirrors `footnote_codes = ""` → null ("no flag"). **Nothing else may be null**: the 33/29 measures had 0 blank or
non-numeric cells in 64 k sampled rows. Suppressed measures are published as `0` beside `N` and **stay `0`** (raw is the
file; 0 is also a real value, so no by-name token can null them). Any unseen token fails the strict cast and rolls back.

## 3. Code changes (existing style; dense; no `dd_clean`)

**`_schemas.py`**
- `type Prefix = Literal["oe", "ce", "sm", "qcew"]`; the docstring becomes "directory/listing and file-name prefix".
- `BlsDatabase` fields, in order (new ones defaulted, docstrings in the same voice): `prefix`, `schemas`, then
  - **`data: Mapping[str, pl.Schema]`**: `{full-match name regex: schema}`. It replaces the hard-coded
    `<prefix>.data.*` → `DATA_SCHEMA`. OE/CE/SM pass `{r"oe\.data\.[A-Za-z0-9.]+": DATA_SCHEMA}` and so on. Every
    pattern admits only `[A-Za-z0-9._]`, so no name escapes a URL or cache path.
  - **`all_data: tuple[str, ...]`**, was `str`: OE/CE/SM pass a 1-tuple. An empty tuple means "no superset: every
    listed data file is a default". Then `quoted` and `docs` as today.
  - **`dialect: Literal["tsv", "csv"] = "tsv"`**: `csv` = comma plus RFC-4180 quoting for every file.
  - **`listing: Literal["iis", "links"] = "iis"`**: `links` means an HTML page whose hrefs name the data files, with
    size and `Last-Modified` from a HEAD per file.
  - **`index: str`** = `"https://download.bls.gov/pub/time.series/{prefix}/"` by default, `.format(prefix=)`-ed; **`urls: Mapping[str, str]`**, defaulting to `TIME_SERIES_URLS = {r"(?P<prefix>[a-z]+)\..+": r"https://download.bls.gov/pub/time.series/\g<prefix>/\g<0>"}`.
    (name regex → `re.Match.expand` template, typed `str`: no `groupdict`/`Any`). Keep the `defaults` property for `dd_clean`, raising on an empty `all_data` (see `_common.py` step 5).
- `QCEW_KEYS`, `QCEW_QTRLY_SCHEMA`, `QCEW_ANNUAL_SCHEMA`, `QCEW_SCHEMAS` (the 5 titles, fetch order as in §1).
  `QCEW: Final = BlsDatabase(prefix="qcew", schemas=QCEW_SCHEMAS, data={r"qcew\.[0-9]{4}_qtrly_singlefile": QTRLY, r"qcew\.[0-9]{4}_annual_singlefile": ANNUAL}, all_data=(), dialect="csv", listing="links", index="https://www.bls.gov/cew/downloadable-data-files.htm", urls={r"qcew\.(?P<y>[0-9]{4})_(?P<k>qtrly|annual)_singlefile": r"https://data.bls.gov/cew/data/files/\g<y>/csv/\g<y>_\g<k>_singlefile.zip", r"qcew\.area_titles": "https://www.bls.gov/cew/classifications/areas/area-titles-csv.csv", ...})`,
  with a docstring (no `en`, data.bls.gov zips, one table per yearly file, `N` + zeros = suppressed). `NULL_TOKENS`
  gains the 3 disclosure columns, with the reason in its docstring.

**`_common.py`**, line by line:
1. `is_data_file(name, db)` (was `prefix`) = `any(re.fullmatch(p, name) for p in db.data)`. `file_schema` returns
   `db.schemas[name]`, else the first `db.data` match, else the existing `ValueError`, whose message lists the patterns.
2. New `file_url(db, name) -> str` (needed by both `download` and `discover`): `file_schema` first, then the first
   `db.urls` match's `.expand()`, else `ValueError`. niquests ignores `base_url` for absolute URLs (verified).
3. `_polite_get(path, headers)` → `_polite(method: Literal["GET", "HEAD"], url, headers)`, which calls `SESSION.request`.
4. `discover`: GETs `db.index.format(prefix=db.prefix)`, then `match db.listing`:
`"iis"` is today's `LISTING_RE` loop; `"links"`: for each `href="…"`, `name = f"{prefix}.{PurePosixPath(urlsplit(href).path).stem}"`, kept when
   `is_data_file` and `file_url(db, name) == href`, deduplicated; then one HEAD (`Accept-Encoding: identity`) per
   `(*db.schemas, *sorted(names))` gives `ListingEntry(name, int(Content-Length), Last-Modified UTC, "table"|"data")`
   (a missing header is a `ValueError`; ~80 requests, ~90 s).
5. New `defaults(db) -> tuple[str, ...]` = `(*db.schemas, *(db.all_data or [e.name for e in discover(db) if e.kind == "data"]))`.
   It replaces the property, and oe/ce/sm stay offline. **Deviation (implemented):** the `BlsDatabase.defaults`
   property is kept, because `dd_clean` (off-limits this round) reads `OE.defaults`; it is documented as "oe/ce/sm
   only, offline" and raises `ValueError` when `all_data` is empty, so `QCEW.defaults` fails loudly instead of
   quietly returning the 5 titles alone. Everything in `dd_scrape` calls `defaults(db)`.
6. `download`: `url = file_url(db, name)`. If `url.endswith(".zip")` the body streams into a
   `tempfile.TemporaryFile(dir=run.dir("bls.qcew"))` (≤324 MB, gone on close), then `zipfile.ZipFile(tmp)` and
   `match zf.infolist(): case [member]:` → `shutil.copyfileobj(zf.open(member), fh, CHUNK_BYTES)` into the same gzip
   `.part` (CRC32 checked → `BadZipFile`; other member counts → `ValueError`). Stamp, rename and 304 logic unchanged.
   **Superseded by §6:** the member now streams through `with_filename`, and there is no 304 logic for qcew.
   **Superseded:** the zip (≤324 MB) is now read into memory, not spooled to a temporary file, and `store_raw` writes
   straight to the stamped name with no `.part` or rename.
7. `sink_bls_to_ducklake`: `separator=","` if `db.dialect == "csv"` else `"\t"`;
   `quote_char='"' if db.dialect == "csv" or name in db.quoted else None`. Nothing else changes.

**`__init__.py`** exports `QCEW`, `defaults`, `file_url`. **`cli.py`**: `DATABASES` gains `"qcew": QCEW`; the `discover`/`fetch` `--db` defaults stay `("oe", "ce", "sm")`.
`database_of_file` uses `is_data_file(name, db)` and its message lists the data patterns. `fetch` builds `todo` from
`bls.defaults(DATABASES[p])` and that `try` catches `_FAILURES` (a qcew listing can fail); `_FAILURES` +=
`zipfile.BadZipFile`. Help: `bls_app` gains "and qcew (QCEW, opt-in: data.bls.gov zipped CSVs, one table per yearly
file)". The `names` and `db` docs mention `qcew.<year>_{qtrly,annual}_singlefile`, `qcew.*_titles` and "qcew is opt-in: --db qcew".

**README**: the intro says "BLS `time.series` databases and the QCEW CSV files". Table row: `qcew` |
`data.bls.gov/cew/data/files/<y>/csv/` | "QCEW: quarterly (`qtr` 1-4) and annual (`A`) census of UI-covered
establishments, employment and wages by area × ownership × NAICS, 1990-, no series_id" | "5 titles + every listed `<y>_{qtrly,annual}_singlefile`, ~11 GB zipped / 76 GB CSV, **opt-in**". Add a prose
paragraph on index-page discovery, zip → gz, `N` + 0 suppression and the disclosure-code nulls; CLI examples
`bls discover --db qcew` and `bls fetch qcew.2026_qtrly_singlefile`; `defaults(CE)` in the Python example; and the 3
qcew null columns under "Strict schemas".

## 4. Tests (offline, `tmp_path` lake; new `test_qcew.py` mirroring `test_ces.py`)

- **Quarterly sink.** A 42-col CRLF file with quoted codes, written literally, with rows `"01000"`, `"5"`, `"31-33"`,
  `"55"` and an empty disclosure (→ null); `C1018` with `"N"` and zeros (stays `N`/`0`); a 1990-style `"-"`
  disclosure (stays `-`); a negative `oty_*_chg` and a `-2.4` pct. Assert `df.schema == {**QCEW_QTRLY_SCHEMA, **LINEAGE_SCHEMA}`,
  leading zeros and hyphens kept, and nulls only in the 3 disclosure columns.
- **Annual sink.** `qtr = "A"`, `avg_annual_pay`, wages > 2^31.
- **`qcew.area_titles`** with mixed quoting, including the comma inside `"Autauga County, Alabama"`, and an all-quoted
  `qcew.industry_titles` row (`"31-33","NAICS 31-33 Manufacturing"`).
- **Rejections.** A blank or `(D)` measure raises `duckdb.InvalidInputException` and leaves the previous table. A
  `separator`/header drift raises the existing `ValueError`.
- **`download` of a zip** through `serve` (an in-memory `zipfile`, `Last-Modified`): the sent URL is
  `https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip`; the `.gz` decompresses to the member's
  bytes and nothing but the `.gz` is left in `run.dir("bls.qcew")`; a 2-member zip gives `ValueError` and a CRC-corrupted zip
  `BadZipFile`, neither leaving a stamped `.gz`; a title URL is fetched as-is (not unzipped).
- **`discover(QCEW)`** against one canned HTML. It contains the 2026 qtrly and 2025 annual NAICS links, a SIC
  `sic_2000_qtrly_singlefile` link, a `2025_qtrly_by_area` link and a duplicate. Assert the sent sequence: GET the index,
  then HEAD the 5 titles and the 2 data URLs. Assert kinds, the size from `Content-Length` and the UTC modified time.
  `defaults(QCEW)` gives the titles plus those 2 (monkeypatched `discover`).
- **`test_common` additions:** `is_data_file` (now `(name, db)`) adds
  `qcew.1990_annual_singlefile`/QCEW → True; `qcew.2025_q1_by_size`, `qcew.20251_qtrly_singlefile`,
  `qcew.2025_qtrly_singlefile/../x`, `qcew.2025_qtrly_singlefile`/CE and `ce.data.0.AllCESSeries`/QCEW → False.
  `file_url` gives the old time.series URL for `oe.series` and `ce.data.0.AllCESSeries` (an unchanged-behaviour
  guard) and the data.bls.gov and www URLs for qcew. The defaults test becomes `defaults(db) == (*db.schemas, *db.all_data)` for OE/CE/SM, with no request sent.
- **`test_cli`:** `bls fetch` with no `--db` makes no qcew call; `bls fetch qcew.area_titles
  qcew.2025_annual_singlefile` routes to `qcew`; `qcew.2025_by_area` is a usage error before any run; `--db qcew` uses
  the monkeypatched `bls.defaults`; a failing qcew listing exits non-zero with the message.

## 5. Verification

1. `just check`: pyrefly 0 errors; `rg -n "cast\(|\bAny\b|type: ignore" packages/` finds nothing.
2. `uv run pytest` green; existing oe/ce/sm tests change only at the `is_data_file`/`defaults` call sites.
3. Regression: `bls discover` output is identical before and after, and `bls fetch oe.release ce.footnote sm.area` gives
   the same row counts. No other oe/ce/sm table is touched.
4. Smoke, smallest first: `bls discover --db qcew` lists 5 tables plus 73 data files, with sizes equal to the §1 zip
   bytes. Then `bls fetch qcew.ownership_titles qcew.size_titles qcew.agglevel_titles qcew.industry_titles
   qcew.area_titles qcew.1990_annual_singlefile qcew.2026_qtrly_singlefile` gives **8 / 10 / 56 / 2,678 / 4,649 /
   930,835 / 3,050,251** rows (the last two hold until 2026 Q2 lands on 2026-12-02). A rerun of the same names is
   `unchanged` for every file (one HEAD each, no GET, no sink; §6), and with `--force` downloads and re-sinks them all.
   Record wall time and peak RSS (`/usr/bin/time -v`).
5. **Full pull, only after the user confirms scope** (11 GB down, ~76 GB CSV): `bls fetch --db qcew`. Expect 78 tables:
   qtrly 1990 ~3.69 M, 1991-2000 4.4-4.7 M each, 2001 ~12.6 M, 2002-2025 14.1-14.8 M each, 2026 3,050,251; annual 1990
   930,835, 1991-2000 1.11-1.19 M, 2001 ~3.17 M, 2002-2024 3.5-3.7 M, 2025 3,089,813. That is ~408 M + ~101 M rows,
   each file within ±6% of CSV bytes / 152 (qtrly) or / 142.5 (annual); the engine's independent count must equal
   the rows written. Then one `python -I` DuckDB query per kind (`union all by name`) checks the null contract and
   invariants: `count(*) - count(col) = 0` for every column but the 3 disclosure codes; disclosure codes only null,
   `N` or `-` (report counts, fail on anything else); year equals the file's year; `qtr` in `1..4` (qtrly) or `A`;
   `size_code = '0'`; the 7-column key is unique per table; orphan codes against the titles are reported, not failed.
   Report the `duckdata/` and run-cache growth.

## 6. Download flow, revised 2026-11-08: a `filename` column, and deciding against the lake (implemented)

The 78 yearly files have two schemas between them, so one table per file is 78 tables with identical schemas and no
way to query a kind without a 37-way `union all`. The sink instead lands every `*_qtrly_singlefile` in one table,
every `*_annual_singlefile` in another and each title in its own, partitioned by the BLS file name and replacing one
file's rows at a time. The download side below is the contract that sink consumes.

**On disk (`_qcew.with_filename`, applied inside `download` to the zip member and to a title CSV alike).** Every QCEW
raw file `run.dir("bls.qcew")/<name>_<stamp>.gz`
(`.cache/raw/bls/qcew/<run start>/<name>_<Last-Modified stamp>.gz`) is the BLS CSV with one trailing column: `,"filename"` appended to the header
line and `,"<name>"` (e.g. `,"qcew.2024_qtrly_singlefile"`) to every other line, inserted before the line's
terminator, which is kept as sent (CRLF on every BLS file today; LF is handled alike; a CRLF split across two chunks is
rejoined). The value is double-quoted like every BLS code: the sink reads with `quote_char='"'`, so it reads the same
bare, but a data file's text columns stay uniformly quoted. A final line without a terminator gets the column and no
terminator. Blank lines (empty, or a lone CR, anywhere) are dropped, because polars reads a blank line as an all-null
row and no QCEW schema admits one. Every QCEW schema ends in `filename: String` (`QCEW_QTRLY_SCHEMA` is 43 columns,
`QCEW_ANNUAL_SCHEMA` 39, each title 3), so `file_schema(QCEW, name)` describes the file on disk and the existing
whole-table sink reads it unchanged; the untagged BLS file now fails the sink's column check. The appender is a
per-line Python loop over 1 MB chunks: ~2-3 ms per MB, so a few minutes over the whole 76 GB pull.

**Deciding against the lake (`_qcew.fetch`; `download(name, run) -> Path` is unconditional).** A bare `--db qcew`
downloads only the files BLS has changed since the lake's copy. The lake already records which upload each file's
rows came from: every row carries `dd_as_at_date` (that download's `Last-Modified`), constant within a
`filename` partition because one sink writes the partition whole. So, per file, in `defaults()` order:

| Lake (`partition_as_at(name[, qtr])`: the one `dd_as_at_date` where `filename = name` (`min` = `max`; none if they differ), read-only attach) | HEAD `Last-Modified` | `fetch` does | `status` | `bytes` / `rows` |
|---|---|---|---|---|
| a stamp | the same instant | nothing: no GET, no sink | `unchanged` | 0 / 0 |
| a stamp | any other instant, earlier or later | downloads and sinks (the lake follows the server) | `downloaded` | the new file's size / the sink's count |
| none (never sunk: a first pull, a new year) | not sent | downloads and sinks | `downloaded` | the new file's size / the sink's count |
| any, with `--force` | not sent, lake not read | downloads and sinks | `downloaded` | the new file's size / the sink's count |

Equality is sound because both stamps are the same header of the same URL (the sink stamps rows from the GET's
`Last-Modified`; the check reads the HEAD's). `data.bls.gov` also answers an exact `If-Modified-Since` with 304
(the QCEW sourcing file, Access), but the title CSVs' server (`www.bls.gov`) was never tested for it, and an explicit comparison
says "same upload" rather than "not newer". `dd_effective_date` and `dd_sourced_at` take no part in the decision: an
`unchanged` file keeps the `dd_sourced_at` of the run that downloaded it.
`defaults()` reads only the page (one GET, no HEAD), so the per-file HEAD moved from the listing into `fetch` rather
than doubling; `discover` still HEADs every file to size it. A lake not migrated through V5 fails the lookup with
`duckdb.CatalogException` before any request (with `--force`, the sink after the download, as before), which the CLI
logs per file and carries on from.

This replaces the earlier resume of a run directory (`--from-existing DIR` for qcew: the most recently completed
`.gz` in DIR re-sunk as `reused`, every older one `skipped`, the rest downloaded). The lake check subsumes it: a sink
cut short is one rolled-back transaction, so after a run dies the lake holds each file's previous upload, its new
one, or none, and a plain rerun downloads exactly the files that are not in the lake at their current upload. The
cost is that the one file whose download completed but whose sink did not is downloaded again rather than re-sunk
from disk. qcew no longer reads `--from-existing`, and since the same day neither do oe/ce/sm: the flag is gone,
they decide against the lake the same way (`ces-extraction-plan.md` §6), and `FetchResult.status` is
`downloaded | unchanged` for every dataset.

**The sink (`_qcew.replace_file_partition`, into `_qcew.qcew_table(name)`).** The table is the file name with its year
dropped: `qcew.2024_qtrly_singlefile` → `lake.raw.bls.qcew.qtrly_singlefile`, `qcew.1990_annual_singlefile` →
`lake.raw.bls.qcew.annual_singlefile`, a title → `bls_table(name)`. The file is read by `_common.typed_file` (the same
strict typed read as oe/ce/sm, comma-separated and quoted, nulling only `QCEW.null_tokens`, the three disclosure
codes), then one DuckLake transaction: `delete ... where filename = <name>` (a whole-partition drop, no delete files);
`insert into ... by name` from the stream; commit only when the rows inserted equal the independent count. So a bad
token or count mismatch leaves the table as it was, and re-sinking a file replaces exactly its own rows. The
time.series sink, `_common.replace_raw_table`, keeps one table per file replaced whole; neither sink knows the other's
layout.

**The tables are a migration (`incubator/V5__raw_bls_qcew.sql`).** The sink never creates a table: V5 creates the schema
`lake.raw.bls.qcew` and declares all seven in it (`qtrly_singlefile`, `annual_singlefile`,
`{area,industry,ownership,size,agglevel}_titles`),
each column exactly the typed frame's (names, order, types: String `varchar`, Int16 `smallint`, Int64 `bigint`,
Float64 `double`, `dd_effective_date` `date`, `dd_as_at_date` and `dd_sourced_at` `timestamptz`), `not null` on every column but the three `*disclosure_code`, and
`set partitioned by (filename)` on each. So the schema is versioned like the `lake.data` tables' (a change ships as a later
migration beside the polars schema), a lake not migrated through V5 fails the sink with `duckdb.CatalogException` rather than getting an
undeclared table, and `insert ... by name` never meets a table it would have to cast into (tests pin each table to the
frame). The time.series datasets differ: V2-V4 create only the schemas `lake.raw.bls.oews`, `lake.raw.bls.ces` and
`lake.raw.bls.sae`, and their sink creates or replaces each table whole. The migrations are written for an empty
lake (plain `create schema` / `create table`): a lake built under an earlier layout is wiped and rebuilt, not
migrated.

**Interaction with the sink.** A forced re-sink is one delete-and-insert transaction on the file's own partition,
cheap and idempotent. `unchanged` relies on nothing but the lake: there is no window in which a file counts as sunk
without its rows having committed.

## Risks / open items

- **Scope:** every scout asked for confirmation. The default pull is ~50× anything in the lake, so get the user's OK
  before step 5. Steps 1-4 are cheap and safe.
- 78 tables (one per yearly file) keep "one table per BLS file" and atomic replaces. Cross-year queries need a
  `union all by name`, which belongs to a later clean layer. A refresh should name the changed years: a bare
  `--db qcew` re-sinks all 76 GB even when every file is a 304. **Revised in §6:** one table per kind, partitioned by
  `filename`, and no conditional GET at all. **Revised again:** a bare `--db qcew` now compares each file's
  `Last-Modified` with its partition's `dd_as_at_date` and skips the unchanged ones, so a refresh need not name
  the changed years.
- The current-year zip grows in place (member `2026.q1-q1…` becomes `q1-q2…`), and the engine takes whatever single
  member is there. A second member is a loud `ValueError`; a bad CRC is a `BadZipFile`.
- Disclosure `-` (undocumented; "non-existent cell" per Q&A #13) stays text; only 5 heads were sampled, so unseen
  tokens fail loudly or show up in step 5's distinct report.
- A redesign of the www.bls.gov index page could make `discover` find no data files, leaving `defaults` = titles only.
  Step 4 asserts 73, and the `file_url` round-trip keeps it from fetching the wrong product.
- The titles are current-vintage (area 2026-09-01) while the data starts in 1990, so orphan historic codes are expected in raw.
- Peak RSS for the 2.24 GB years is extrapolated. If step 4 shows it high, cap DuckDB `memory_limit`/`threads`.
