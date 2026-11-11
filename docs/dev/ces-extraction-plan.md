# CES extraction plan (`packages/dd_scrape`)

> **Note (2026-11-06):** the implementation was simplified after this plan was written: `inspect`, `parse_series_id`, the `series_id` layouts and `check_invariants` are gone, the data checks are reduced to the schema and null tokens, and the CLI is now `dd-scrape bls discover|fetch`. See `packages/dd_scrape/README.md` for current behaviour.
> **Note (2026-11-08):** the sidecar cache, the parquet outputs and `not_modified` are gone too: every file now lands in the lake's raw layer (`lake.raw.bls.ces.*`, `lake.raw.bls.sae.*`), and what `fetch` downloads is decided against the lake (§6).
> **Note (2026-11-11):** sections 1 to 5 keep the names of the original design. As built, the descriptor is the attrs class `BlsDatabase` (`bls/_schemas.py`), the code is in `bls/_common.py` and `bls/_ces.py`, the cache is `.cache/raw/bls/<ces|sae>/<run stamp>/<name>_<Last-Modified stamp>.gz` (not `.cache/bls/<prefix>`), and every table ends with the three lineage columns `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` ([ARCHITECTURE.md](ARCHITECTURE.md), "Lineage").

Decisions drawn from the CES and SAE scouting notes, now `docs/sourcing/bls/` (`CES_*.md`, `SAE_*.md`) and
`docs/knowledge-base/bls/{ces,sae}/` (listings of 2026-11-03: `ce` stamped 2026-10-14, `sm` stamped 2026-10-20, latest period 2026 M09).
OEWS conventions (`oews-extraction-plan.md`) carry over unless this doc says otherwise. **OEWS outputs must not change.**

## 1. What "all CES data" is

Two `time.series` databases: `ce` (national, 64 files, 55 of them data) and `sm` (state and metro, 97 files, 86 data, plus `arcsm/`).
Each `All*` data file is the union of every other data file in its directory. For ce, the 50 supersector files sum to
80,955 B less than `AllCESSeries`, and that gap is the 4 rate series found only there. An 8 MB head matched row for row.
For sm, the 61 state files plus 8 state-00/99 series match `AllData` to within 3 B, and the first 26,418 Alabama rows are byte-identical.
So by default we fetch `All*` + `*.series` + every mapping file, and every other data file can be fetched by name, the same
way OEWS treats `oe.data.0.Current`. Output is `raw/<bls file name>.parquet`, e.g. `raw/ce.data.0.AllCESSeries.parquet`.

| DB | Default `fetch` (rows excl. header) | Bytes |
|---|---|---:|
| ce | `ce.data.0.AllCESSeries` (~8.38 M rows) | 352,073,266 |
| ce | `ce.series` (22,049) | 3,941,924 |
| ce | `ce.industry` 850, `ce.datatype` 41, `ce.supersector` 22, `ce.footnote` 7, `ce.period` 13, `ce.seasonal` 2 | 62,815 |
| | **ce total, 8 files** (gzip transfer ~48 MB) | **356,078,005** |
| sm | `sm.data.1.AllData` (~9.94 M rows) | 546,929,070 |
| sm | `sm.series` (22,927) | 1,880,196 |
| sm | `sm.industry` 310, `sm.area` 433, `sm.data_type` 13, `sm.state` 55, `sm.supersector` 22, `sm.period` 13, `sm.seasonal` 2, `sm.footnote` 2 | 30,078 |
| | **sm total, 10 files** | **548,839,344** |
| | **Default pull, 18 files** | **904,917,349** |

Subsets that are fetchable by name but not by default: the 54 other `ce.data.*` files (50 by supersector a/b/c, plus `01a`, `02b`, `03c`, `Goog`),
428,618,444 B. The 85 other `sm.data.*` files (`0.Current` = AllData for 2006 and later, 61 per-state, `54`..`76` cross-state), 1,224,819,427 B.
`ce.txt`, `ce.contacts`, `sm.txt` and `sm.contacts` are prose: `discover` lists them as `doc` and nothing converts them.
**Out of scope:** `sm/arcsm/` and `ee/`. These are SIC-era archives, frozen in 2005 and 2003, with no series or mapping files and no join to NAICS codes.
`LISTING_RE` already skips `<dir>` rows. The data-file names are **not stored in code**: every `<prefix>.data.*` file has
the same schema and checks, so `bls.is_data_file` recognises one by pattern (`<prefix>.data.[A-Za-z0-9.]+`), the live
listing (`discover`, kind `data`) is their universe, and the READMEs (which misspell several) are never the source.
Only the superset file is named, as `Database.all_data`.

## 2. Schemas (exact `pl.Schema`, all String unless typed; `?` = nullable)

The read is the same as OEWS: `infer_schema=False`, strip header names and every value, null-token, strict cast. CES has **no quoted files**, so
`quote_char=None` everywhere. `ce.period` and `sm.period` are LF-only and polars handles them. Their padded `mm`/`month` values are trimmed by the existing strip.

| File(s) | Schema |
|---|---|
| `ce.data.*`, `sm.data.*` (shared `DATA_SCHEMA`, the same one as `oe.data.*`) | `series_id, year: Int16, period, value: Float64?, footnote_codes?` |
| `ce.series` | `series_id, supersector_code, industry_code, data_type_code, seasonal, series_title, footnote_codes?, begin_year: Int16, begin_period, end_year: Int16, end_period` |
| `sm.series` | `series_id, state_code, area_code, supersector_code, industry_code, data_type_code, seasonal, benchmark_year: Int16, footnote_codes?, begin_year: Int16, begin_period, end_year: Int16, end_period` |
| `ce.industry` | `industry_code, naics_code, publishing_status, industry_name, display_level: Int8, selectable: Boolean, sort_sequence: Int16` |
| `sm.industry` | `industry_code, industry_name` |
| `ce.datatype`, `sm.data_type` | `data_type_code, data_type_text` |
| `ce.supersector`, `sm.supersector` | `supersector_code, supersector_name` |
| `ce.footnote`, `sm.footnote` | `footnote_code, footnote_text` |
| `ce.seasonal`, `sm.seasonal` | `seasonal_code, seasonal_text` |
| `ce.period`, `sm.period` | `period, mm, month` |
| `sm.state` / `sm.area` | `state_code, state_name` / `area_code, area_name` |

**The nullable columns are the same as in OEWS:**

| Column | Token | Meaning |
|---|---|---|
| `*.data.*.value` | `-` | Suppressed. The footnote says why (ce: `A`, the 2025 lapse in appropriations, 3,902 rows). sm: 65 rows, all `SMU53451040000000001` (Tacoma-Lakewood total nonfarm, NSA) 1982-1986, with **no** footnote: listed in `SM.unfootnoted_gaps` |
| `*.data.*.footnote_codes` | `""` | No footnote (ce `A B D E F P`, sm `C P`) |
| `ce.series.footnote_codes`, `sm.series.footnote_codes` | `""` | No note (ce: `I` on 8,272 series. sm: empty on every row) |

`ce.industry.naics_code` has `-` on 37 aggregate rows. That is a sentinel, not a blank, so it **stays the String `-`** and is not nullable.
This matches how OEWS keeps `sector_code = "-"`. Every code column (`data_type_code` includes `C1 C2 C3 RR`, `industry_code`, `state_code`, `area_code`) is String.
The raw layer adds no derived columns: decomposing `series_id` is left to `parse_series_id` and to later layers.

**Invariants**, run on the written parquet in one collect. A failure deletes the `.part`, and the cache stays, so a rerun is a 304 plus reconvert.
*(Superseded by §6: a failed sink rolls back, and a rerun downloads that file again.)*
- Every non-nullable column has 0 nulls. Every raw line has `len(schema)-1` tabs, and rows = source lines (the existing structural pass).
- Data files: `footnote_codes` is a comma-separated list (`E,F` occurs once, ce 2025 M10) and every check splits it. `value` is null exactly when a listed code is in `suppressed`
  (ce `("A",)`, sm `()`), except that a null with no footnote passes on the series in `unfootnoted_gaps` (sm: Tacoma, above), so any other sm `-` fails loudly. On the ~1.1 M sampled ce rows,
  every `A` row has `-` and every `-` row has `A`. `footnote_codes` must be null or in the DB's data-footnote set. `period` must be in `M01`..`M13`. `period == "M13"` implies the series is `U`.
  `series_id` must have the DB length (13/20) and the `CE`/`SM` prefix. For ce only, datatypes `19 20 25 36 37` may appear only at `M03 M06 M09 M12`.
- Series files: the concatenated layout columns must rebuild `series_id`, the length must be exact, `supersector_code == industry_code[:2]`, `begin_period`/`end_period` must be in `PERIODS`, and `footnote_codes` must be in the
  series set (ce `("I",)`, sm `()`).
- The new generic checks (footnote set, id length/prefix, M13 ⇒ U) also hold for OEWS today: all OE data footnotes are 4/5/8, all ids are 25 chars, and OE has no M13. So OEWS output is unchanged.

## 3. Code structure: one engine module, thin per-survey descriptor modules

**Decision:** move the machinery from `oews.py` into `bls.py`, parameterised by a generic descriptor `Database[T: str, F: str](NamedTuple)`.
`oews.py` and `ces.py` become pure data: Literals, schemas, layouts and one `parse_series_id` each.
1. CES needs every engine function (HTTP, cache, scan, sink, invariants). Copying ~400 lines would mean two retry policies and two drifting caches.
2. Every survey difference is data (paths, schemas, tokens, layouts, footnote sets), so the descriptor holds it and no flags or callbacks are needed.
3. `T` (the fixed-table Literal) and `F` (the series_id field Literal) flow through `fetch[T, F](db, names: Sequence[T | DataFile])`: fixed
   tables are checked by pyrefly, data files by pattern (`DataFile = NewType("DataFile", str)`, made only by `data_file`/`is_data_file` of the `bls` module),
   and the CLI validates both with a cyclopts validator.
4. The engine functions stay as dense as they are now (`download`, `scan_table`, `check_invariants`, `convert`, `fetch`). They gain one `db` parameter and no new helpers.
5. OEWS keeps its paths, sidecars and outputs. Only call sites change (`convert(OE, ...)`), and the OEWS tests then prove the behaviour is the same.

```python
class Database[T: str, F: str](NamedTuple):  # bls.py; no field named index/count (tuple methods)
    prefix: Literal["oe", "ce", "sm"]  # -> /pub/time.series/<prefix>/ and .cache/bls/<prefix>
    survey: Literal["OE", "CE", "SM"]  # series_id prefix
    schemas: Mapping[T, pl.Schema]  # every fixed table (mappings + series); key order = fetch order
    all_data: DataFile  # the superset data file; data files use DATA_SCHEMA and are recognised by pattern
    defaults: tuple[T | DataFile, ...]  # mappings + series + all_data
    series: T
    docs: frozenset[str]
    nullable: Mapping[T, Mapping[str, str]]  # {column: null token}
    quoted: frozenset[T]  # quote_char='"' and no ragged pass (only oe.occupation)
    layout: Mapping[F, tuple[int, int]]  # series_id slices; non-survey keys are series columns
    id_len: int  # 25 / 13 / 20
    periods: tuple[str, ...]  # ("A01",) / M01..M13
    data_footnotes: tuple[str, ...]  # ("4","5","8") / A B D E F P / C P
    suppressed: tuple[str, ...]  # value null <=> footnote in this: 4 5 8 / A / ()
    series_footnotes: tuple[str, ...]  # 1 2 3 / I / ()
    checks: Mapping[T, tuple[pl.Expr, ...]]  # survey-only extras per fixed table: supersector slice
    data_checks: tuple[pl.Expr, ...]  # survey-only extras on every data file: ce quarterly periods
    lookups: Mapping[F, tuple[T, str, str]]  # inspect: field -> (mapping file, code col, label col)
```

- `schemas.py` (polars and typing only, so nothing cycles) holds every `pl.Schema` and null-token map: `DATA_SCHEMA`/`DATA_NULLABLE`, the shared CES
  mapping schemas, `OE_SCHEMAS`/`CE_SCHEMAS`/`SM_SCHEMAS` and their `*_NULLABLE`, keyed by the fixed-table Literals `OeTable`, `CeTable`, `SmTable`, which live there too.
- `bls.py` holds `Database`, `DataFile`, `ListingEntry`, `CacheMeta` (unchanged closed TypedDict), `Download`, `FetchResult[T]`, the 3 errors,
  `_get`/`_RETRY`, `is_data_file(name, prefix) -> TypeIs[DataFile]`, `data_file(prefix, name) -> DataFile`, `is_table(name, db) -> TypeIs[T | DataFile]`,
  `schema_of(db, name) -> (schema, nullable)` (a `ValueError` for another database's file), `parse_listing(db, html)` (kinds `table`, `data`, `doc`, `unknown`),
  `discover(db)`, `download(db, name, cache)`, `scan_table`, `check_invariants`, `convert`, and `fetch(db, names, out=, cache=, force=)`.
- `oews.py` keeps `OeDoc`, `Period`, `AreaType`, the footnote Literals, `DEFAULT_TABLES`, `SERIES_ID_LAYOUT`, `SeriesId` and `parse_series_id`, re-exports
  `SCHEMAS`/`NULLABLE` from `schemas.py`, and builds `OE: Final = Database(...)` with `all_data = data_file("oe", "oe.data.1.AllData")`.
- `ces.py` holds `CeSeriesId(survey, seasonal, industry_code, data_type_code)`,
  `SmSeriesId(survey, seasonal, state_code, area_code, industry_code, data_type_code)`, `CE`, `SM`, and one
  `parse_series_id(s) -> CeSeriesId | SmSeriesId` that matches on `(len, prefix, seasonal in S/U, slices alnum)`.
  `Seasonal = Literal["S", "U"]`, `CePeriod = Literal["M01", ..., "M13"]`, `CeDataFootnote`/`SmDataFootnote` and `CeSeriesFootnote` are Literals.
- **Download change (transport only, every DB):** send `Accept-Encoding: gzip` and match on `Content-Encoding`. `gzip` is streamed through
  `zlib.decompressobj(wbits=31)`: wire bytes are checked against `Content-Length` when it is present, and the download must end with `eof and not unused_data`, so the gzip trailer's CRC32 and ISIZE
  prove the file is complete even when the response is chunked. `identity` keeps today's path. Any other encoding is a `PermanentError`. The cache always holds the **decompressed** file, and the
  sidecar `content_length` is still the on-disk size, so existing `.cache/bls/oe` sidecars stay valid and keep returning 304. AllCESSeries goes from 352 MB to a 47.5 MB transfer.
  *(Superseded by §6: there are no sidecars and no conditional GET.)*

## 4. CLI (cyclopts sub-apps per survey; the top-level OEWS commands stay)

```
dd-scrape [--verbose] discover | fetch | inspect           # unchanged: aliases of `oews ...`
dd-scrape oews discover | fetch [OeTable...] [--out raw] [--cache .cache/bls/oe] [--force] | inspect ID
dd-scrape ces discover [--db ce --db sm]                     # both listings by default, sorted kind, name
dd-scrape ces fetch [NAMES: ce/sm fixed table or <prefix>.data.* ...] [--db ce|sm ...] [--out raw] [--cache-root .cache/bls] [--force]
dd-scrape ces inspect SERIES_ID [--raw raw]                  # 13-char CE or 20-char SM, decided by prefix
```

- `oews_app`/`ces_app` are `App(name=...)` instances registered on `app`. The 3 OEWS functions are registered on both `app` and `oews_app`.
- `ces fetch` with no names fetches `CE.defaults` and then `SM.defaults`, limited by `--db`. Names are `str` with a cyclopts validator
  (`is_table(n, CE) or is_table(n, SM)`, a usage error otherwise) and go to their DB by `is_table(n, CE)`. A data file is validated by
  pattern only, so a misspelt one is a 404 at fetch time rather than a usage error.
  `--cache-root` gets `/<prefix>` appended, which is why it is not called `--cache`.
- One generic `_fetch_report[T, F](db, names, out, cache, force) -> list[str]` in `cli.py` holds today's print, catch and failed-list
  loop, and each `fetch` command calls it. One generic `_inspect(db, parts, raw)` replaces the OEWS-only body, using `db.lookups`.

## 5. Verification

1. `uv run pyrefly check` gives 0 errors. `rg -n "cast\(|\bAny\b|type: ignore" packages/` returns nothing. `uv run ruff check` and `uv run ruff format --check` pass.
2. `uv run pytest`, using inline fixtures written to `tmp_path`:
   - `test_oews.py`: only the call sites change (`convert(OE, ...)`, `monkeypatch.setattr(bls, "_get", ...)`). Every assertion stays as it is.
   - `test_ces.py`, series_id: `CES0000000001`, `CEU00000000C1`, `CEU05000000RR`, `SMS01000000000000001`, `SMU19197802023800001`, plus padded variants.
     Each must split correctly and `"".join(parts) == id`. Rejected: wrong length, `OE`/`CU` prefix, seasonal `X`, a CE prefix on 20 chars, `;`.
   - `test_ces.py`, data (`series_id` padded to 17/30, `value` padded to 12, CRLF): `-17` gives -17.0, `-` with `A` gives null, `P`/`C` keep their values, M13 on a U series is fine.
     Rejected: `-` without `A`, `A` with a value, `-` in sm, M13 on an S series, footnote `Z`, a 12-char id, dt `25` at `M05`.
   - `test_ces.py`, series and mappings: `ce.series` with `I` and with empty footnote, `sm.series` with `benchmark_year`, a tampered id or supersector that must fail,
     `ce.industry` keeping `naics_code` `-`, `part 238` and `21221,3,9` as strings, an LF-only `ce.period` with padded `JAN  ` stripped to `JAN`,
     and the defaults holding the All* files and no subsets; the data-file pattern on real listing rows (`sm.data.49.VirginIslands`
     is `data`, an unseen `sm.data.99.Atlantis` too, `ce.data.0/../x` never), and `fetch(CE, [SM.all_data])` raising before any request.
   - `test_bls.py`: `download` against a real `socket.socketpair()`-backed `HTTPResponse`. Cases: a gzip body with Content-Length, a truncated gzip
     (`TransientError` and no `.part` left), and chunked identity. Plus `parse_listing` on an sm snippet whose `<dir> arcsm` row is skipped.
3. OEWS regression: before refactoring, copy `raw/oe.*.parquet` to the scratchpad. After the refactor, `dd-scrape fetch` must report `not_modified` for all 11 files.
   *(Now, §6: a rerun of `bls fetch --db oe` reports `unchanged` for all 11.)*
   Each reconverted frame must `.equals()` its copy, and the metadata may differ only in `fetched_at`.
4. Smoke test on the smallest files: `dd-scrape ces fetch sm.footnote ce.seasonal`, run twice (the second run gives `not_modified`; now `unchanged`, §6). Then `ce.period sm.period ce.industry
   sm.state ce.series sm.series ce.data.00a.TotalNonfarm.Employment sm.data.49.VirginIslands` (217 KB and 1.36 MB data files). Then `dd-scrape ces inspect CES0000000001`.
5. Full pull: `dd-scrape ces fetch`. Expect 18 parquet files. Row counts: ce data 8.38 M and sm 9.94 M (both estimates within 0.1%), ce.series 22,049, sm.series
   22,927, and the mapping counts in section 1. Then run a one-off polars anti-join (`python -I`, script kept outside `.cache`): every data `series_id` must be in `*.series`, and the other way round.
6. One-off superset audit, recommended before trusting the defaults: fetch every subset into the scratchpad (`--out`/`--cache-root` there,
   ~1.65 GB raw and ~0.25 GB gzip). Anti-join each subset on `(series_id, year, period)` against its All* file and require value equality. If anything is missing,
   add that file to the defaults and record it here.

## Risks / open items

- gzip is a recent server behaviour that contradicts the first OEWS scouting notes. We handle both encodings, and the gzip trailer guards completeness. *(The OEWS sourcing file, `docs/sourcing/bls/OEWS_occupational_employment_and_wage_statistics.md`, records the current behaviour.)*
- The superset claims rest on byte arithmetic and head samples (step 6 settles them). Footnotes `D/E/F`, multi-code footnotes, `-` in sm, and A-with-value
  were not seen in the samples. They fail loudly, and the fix is a Literal or tuple edit.
- `class Database[T, F](NamedTuple)` under pyrefly strict is not yet proven. Fallback: a non-generic descriptor over `str` with the per-module `TypeIs` kept at the CLI.
- Each pull overwrites a vintage. Benchmarks rewrite up to 5 years every Feb (national) and Apr (state), and ~900 sm series were deleted in 2026.
  `last_modified` is in the parquet metadata, and snapshotting vintages belongs to a later layer.

## 6. Download flow, revised 2026-11-08: deciding against the lake (implemented)

The same flow as QCEW's (`qcew-extraction-plan.md` §6), over whole tables instead of partitions. A bare `bls fetch`
downloads only the oe, ce and sm files BLS has changed since the lake's copy. Every row of `lake.raw.bls.<dataset>.<table>`
carries `dd_as_at_date`, the `Last-Modified` of the upload it came from, constant across the table because
`replace_raw_table` writes it whole from one raw file. So, per file, `_oews.fetch` / `_ces.fetch`:

| Lake (`_common.table_as_at(db, name)`: `max(dd_as_at_date)` of `bls_table(name)`, read-only attach) | HEAD `Last-Modified` (`served_modified`) | `fetch` does | `status` | `bytes` / `rows` |
|---|---|---|---|---|
| a stamp | the same instant | nothing: no GET, no sink | `unchanged` | 0 / 0 |
| a stamp | any other instant, earlier or later | downloads and sinks (the lake follows the server) | `downloaded` | the new file's size / the sink's count |
| none: no such table yet (the sink creates it) or no rows | not sent | downloads and sinks | `downloaded` | the new file's size / the sink's count |
| any, with `--force` | not sent, lake not read | downloads and sinks | `downloaded` | the new file's size / the sink's count |

A missing dataset schema (`lake.raw.bls.oews`, `.ces` or `.sae`: V2-V4 never applied) is a `duckdb.CatalogException` from the lookup, before any request.

**Why a HEAD and equality, not `If-Modified-Since`.** The earlier download already sent `If-Modified-Since`, so a GET
conditional on the lake's stamp was the obvious port, one request per file either way. But `download.bls.gov` answers
`304` to any date at or after the file's `Last-Modified` (checked 2026-11-08 on `oe.release`: the exact stamp, +1 s
and +1 day all give 304), so a 304 means "not newer", and a file BLS rolled back to an older upload would keep the
lake's newer rows. A HEAD costs the same one request for a file that has not changed and one extra (plus the 1 s
polite delay) only for a file that has, next to a download of megabytes to gigabytes. It also keeps `download`
unconditional and makes `unchanged` mean what it means for qcew: the lake holds the very upload BLS serves.

**`--from-existing` is gone.** It made each download conditional on the newest copy in an earlier run directory and
sank that copy on a 304 (`not_modified`). With the lake as the baseline it is redundant, as it was for qcew: a sink
cut short is one rolled-back transaction, so after a run dies each table holds its previous upload or its new one,
and a plain rerun downloads exactly the files the lake lacks at their current upload. The cost is that the one file
whose download completed but whose sink did not is downloaded again rather than re-sunk from disk. `RawFile` lost
its `status` (always `downloaded` now), and `FetchResult.status` is `downloaded | unchanged` for every dataset. Run
directories are lineage only: nothing reads them again.
