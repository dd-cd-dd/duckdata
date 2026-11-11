# QCEW raw data: fit with the lake and the BLS engine

Observed **2026-11-07** (all requests made with `User-Agent: duckdata-scout (cd@mallard.fish)`, HEAD only,
except for one GET each of the directory listings and the QCEW data-files page). This is a scout note for the planner
and contains no code.

## Bottom line

**There is no `en` database any more.** `https://download.bls.gov/pub/time.series/en/` returns **HTTP 404**, and so do
`en/en.series`, `en/en.txt`, `.../en` and `.../EN/`. The `/pub/time.series/` listing has no `en` entry, and the LABSTAT
`overview.txt` "LIST OF DATABASES" no longer names EN. `compressed/tape.format/` has no `en` file either.
QCEW is now published only as **zipped CSVs on a different host**:
`https://data.bls.gov/cew/data/files/<year>/csv/<year>_<qtrly|annual>_singlefile.zip`. The index is
`https://www.bls.gov/cew/downloadable-data-files.htm` (last modified August 28, 2026).
**So the computed task's premise, a `BlsDatabase` descriptor `EN` over `time.series/en`, cannot be built.** Raw QCEW can
still land in `lake.raw.bls` one table per BLS file, but it needs a sibling download path, because the `time.series` engine
does not fit it (see the next section).

## Why the `time.series` engine does not fit QCEW as is

| Engine assumption (`_common.py` / `_schemas.py`) | QCEW reality |
|---|---|
| Host `download.bls.gov`, path `REMOTE_ROOT / prefix` | Host `data.bls.gov`, path `/cew/data/files/<year>/csv/`. Title files are on `www.bls.gov/cew/classifications/...` |
| `discover` parses an IIS `<pre>` listing | `https://data.bls.gov/cew/data/files/` returns **403** (no listing). The universe is the year links on the HTML page above |
| Body is the TSV itself; `download` re-gzips it into the run dir | Body is a **ZIP** (`application/zip`, already deflated). polars `scan_csv` cannot read a zip, so the member must be extracted to `.gz`, or read some other way (see open questions) |
| `separator="\t"`, no quoting except `oe.occupation` | Comma-separated CSV with quoted text fields (per the BLS layout pages) |
| `DATA_SCHEMA` (`series_id, year, period, value, footnote_codes`) is shared by every data file | Wide rows: 42 columns in the quarterly singlefile (the 47-field layout minus 5 `*_title` fields, which singlefile excludes). The annual file has its own layout |
| One `all_data` superset per database | No superset across years: **one file per year** (quarterly 1990..2026, annual 1990..2025) |
| `bls_table(name)` = the name after its database code, lowercased with `.`→`_`, in the dataset's schema | `qcew.2024_qtrly_singlefile` would become `lake.raw.bls.qcew.2024_qtrly_singlefile`, whose table name starts with a digit and must be quoted in DuckDB. *(As built: `_qcew.qcew_table` drops the year, so the yearly files of a kind share `lake.raw.bls.qcew.qtrly_singlefile` or `annual_singlefile`.)* |
| `is_data_file` = `<prefix>.data.[A-Za-z0-9.]+` | Names contain `_` and have no `.data.` |
| IIS server: ETag useless, Range ignored, `Accept-Encoding: gzip` honoured | `data.bls.gov` (Apache-style): `Accept-Ranges: bytes`, a real per-file `ETag`, `Last-Modified` present. gzip transfer is moot for a `.zip`, and a HEAD with gzip on `/cew/data/api/...csv` reported `content-length: 20` (unreliable) |

What *does* carry over unchanged: the `Run` directory and stamped raw names, the
`dd_effective_date` / `dd_as_at_date` / `dd_sourced_at` lineage, the polite single session, the tenacity layer, and `sink_bls_to_ducklake`'s strict-cast →
`collect_batches` → one-transaction CTAS with an independent row count. `Last-Modified` is present on every QCEW file,
so the stamp and `If-Modified-Since` logic apply. A 304 was **not tested** against data.bls.gov. *(Update 2026-11-08:
qcew sends no conditional GET at all; `fetch` skips a file whose lake partition already carries the `Last-Modified`
a HEAD reports (`--force` overrides), and every raw file carries a
trailing `filename` column, so the yearly files of a kind share one table partitioned by it, declared by
`incubator/V5__raw_bls_qcew.sql` rather than created by the sink. See `qcew-extraction-plan.md` §6.)*

## Sizes (HEAD `Content-Length`, 2026-11-07)

Data, NAICS-based single files (`https://data.bls.gov/cew/data/files/<y>/csv/<y>_<kind>_singlefile.zip`):

| Set | Files | Zip bytes | Est. CSV (zip x7) | Est. rows |
|---|---:|---:|---:|---:|
| `2025_qtrly_singlefile.zip` (latest full year; LM 2026-08-21) | 1 | 286,989,289 | ~2.0 GB | ~8-12 M |
| `2026_qtrly_singlefile.zip` (Q1 only so far; LM 2026-08-21) | 1 | 68,947,328 | ~0.5 GB | ~2-3 M |
| `2024_qtrly_singlefile.zip` | 1 | 304,826,526 | ~2.1 GB | ~8-12 M |
| Quarterly 2021..2026 (last 5 years + current) | 6 | ~1.60 GB | ~11 GB | ~45-65 M |
| Quarterly 2001..2026 | 26 | ~7.46 GB | ~52 GB | ~200-280 M |
| **Quarterly 1990..2026 (everything NAICS)** | 37 | **8,798,082,105** | **~62 GB** | **~250-350 M** |
| Annual 1990..2025 (`2026_annual` is 404) | 36 | 2,205,878,693 | ~15 GB | ~60-90 M |

- Per-year zip sizes: 1990 72 MB, 1991..2000 122-134 MB, 2001 168 MB, then **2002..2025 between 271 and 324 MB** (the max
  is 2023, 323,674,437). The jump in 2001/2002 is presumably the start of fuller detail. Years before 2013 were last modified in 2015.
- Row estimates are **estimates**: zip x7, at ~200-250 B per 42-field row. The real figure needs one file, or the zip
  central directory (a ~64 KB Range GET; the server sends `Accept-Ranges: bytes`), which this scout did not fetch.
- 1975..1989 NAICS files are `<y>_<qtrly|annual>_naics10_totals.zip` (ownership totals only). SIC files for 1975..2000
  are under `/cew/data/files/<y>/sic/csv/`. Both are out of scope for a default pull.

Code-title (mapping) files, plain CSV, small:

| URL (`https://www.bls.gov/cew/classifications/...`) | Bytes | Last-Modified |
|---|---:|---|
| `industry/industry-titles.csv` | 164,248 | 2026-09-01 |
| `areas/area-titles.csv` | 175,141 | 2024-09-05 |
| `ownerships/ownership-titles.csv` | 230 | 2026-09-01 |
| `size/size-titles.csv` | 421 | 2026-09-01 |
| `aggregation/agg-level-titles.csv` | 2,750 | 2026-09-01 |

There is no series file: a QCEW row is keyed by `area_fips, own_code, industry_code, agglvl_code, size_code, year, qtr`.
Layout: `https://www.bls.gov/cew/about-data/downloadable-file-layouts/quarterly/naics-based-quarterly-layout.htm`.

## Feasibility on this machine (16 cores, 31 GB RAM, 156 GB free on `/`, lake today 213 MB)

| Resource | Full quarterly 1990..2026 (37 files) | Last 5 years + current (6 files) |
|---|---|---|
| Download | 8.8 GB over 37 sequential GETs | 1.6 GB |
| Run cache (gz level 1 of the extracted CSV, kept) | ~12-16 GB est.; plus one transient zip (≤324 MB) at a time | ~2.5-3 GB |
| Lake parquet (42 mostly-numeric columns, ~20 MB files) | ~9-13 GB est. (~zip size x1-1.5); DuckLake keeps replaced files until expiry | ~2-2.5 GB |
| Peak RSS per sink | The largest single file (~2.3 GB CSV) is between the measured 1.41 GB (2.76 GB RSS) and 3.8 GB (4.66 GB RSS) data points, so **~3-4.5 GB**, with wider rows adding some buffer | same |
| Wall time | ~1 min per year (download ~15 s at ~20 MB/s, unzip→gzip-1 ~15-20 s, count + sink ~10-20 s): **~30-45 min** | **~6 min** |

**Verdict:** a single-shot pull of everything is feasible on disk, memory and time. The engine sinks one file at a time,
so memory is bounded by the largest year and does not depend on how many years are pulled. It is still a
~45-minute, ~25-30 GB-on-disk job, though. The `bls` defaults today total ~2.5 GB and run in minutes.
**The default should be the 5 title files plus the quarterly singlefiles of the last 5 years + the current year.**
Every other year (and every `annual_singlefile`) should be fetchable by name. That mirrors `oe.data.0.Current` /
`ce.data.<n>.*`: a subset reachable by name, never by default.

## Decisions

| Question | Answer |
|---|---|
| `EN` `BlsDatabase` over `time.series/en`? | **Not possible**: the directory is gone (404). |
| Single-shot superset by default? | No superset exists. Feasible to pull all 37 years, but the default should be titles + 2021..2026 quarterly (~1.6 GB). |
| In the CLI default `--db` tuple / `just seed`? | **No.** The host, container, format and size all differ. Make it opt-in (e.g. its own `--db qcew`, or a sibling `fetch` command of its own) so `just seed` stays ~2.5 GB and fully `time.series`. |
| Does global `NULL_TOKENS` survive? | Vacuously: QCEW has no `value` / `footnote_codes` column, so nothing is nulled. Per BLS docs, suppressed cells carry `disclosure_code = "N"` with zeroed measures, and a blank disclosure code means disclosed. Keeping `""` as text matches the `naics_code = "-"` precedent. Whether any numeric field is ever blank needs a sample (open question). |
| `BlsDatabase` field changes? | Bending it would need host/base path, archive kind, separator, quoting, a year→URL rule and no `discover`. **Recommend a separate NamedTuple descriptor** (e.g. `QcewSource`) beside `BlsDatabase`, sharing `Run`, `RETRY`, `SESSION` (its `base_url` is `download.bls.gov`, so absolute URLs are needed) and the sink body. `all_data: str` → tuple is moot. |
| Schema migration? | **None needed.** Tables land in the raw layer, created by CTAS as the time.series tables are; the lake's 20 MB target file size (V1) applies automatically. *(Superseded 2026-11-08: `incubator/V5__raw_bls_qcew.sql` declares the seven QCEW tables, typed and partitioned by `filename`, and the sink no longer creates them; plan §6.)* |
| Table naming | One table per BLS file, named for it: one per year and kind, beside `lake.raw.bls.qcew.industry_titles`, ... *(Superseded 2026-11-08: one table per kind, `lake.raw.bls.qcew.qtrly_singlefile`, partitioned by `filename`; plan §6.)* |

## How OEWS/CES were committed (to mirror)

- `6843d14` "Add BLS OEWS and CES extraction (dd_scrape) with docs and tests" put source docs first
  (`bls-<survey>-flat-files.md`, `<survey>-program.md`, `<survey>-series-id-and-parsing.md`, `<survey>-extraction-plan.md`),
  then code, tests and the README in one commit.
- Later refactors were each one focused commit with a "what" title and a "why" body (`fc21a97`, `6c68471`, `7e755b4`,
  `b64ba5a`, `217f730`), and each kept `packages/dd_scrape/README.md` in step with the code.
- For QCEW: one commit for docs (this note, a source doc, the plan), then one for code + tests + README.

## Open questions

1. The user asked for "the same pattern as oews and ces". Is a sibling QCEW source on `data.bls.gov` (zip CSV, per-year
   files) acceptable, given that the `time.series/en` route no longer exists?
2. Default year window: last 5 years + current (BLS Open Data's window), or all 1990..2026? Should the annual singlefiles
   be in the default at all?
3. Should the raw cache keep the server's `.zip` byte-for-byte (truest lineage), with the sink reading the member, or
   should it keep a re-gzipped CSV as the engine does today? polars `scan_csv` cannot open a zip member lazily.
4. Exact rows/bytes per file, CRLF vs LF, which fields are quoted, and whether any numeric field is ever blank or `-`:
   this needs one sampled file, read with `python -I` from a fresh scratch directory.
5. Does `If-Modified-Since` give 304 on `data.bls.gov`? It has a real ETag, so `If-None-Match` is an option too.
   *(Moot since 2026-11-08: qcew never sends a conditional request; it compares a HEAD's `Last-Modified` with the
   lake's `dd_as_at_date` for the file instead.)*
6. Do the other scouts' schema findings change the `NULL_TOKENS` answer (e.g. blank `lq_*` / `oty_*` fields on rows
   with no prior year)?
