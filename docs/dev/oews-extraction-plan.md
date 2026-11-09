# OEWS extraction plan (`packages/dd_scrape`)

> **Note (2026-11-06):** the implementation was simplified after this plan was written: `inspect`, `parse_series_id`, the `series_id` layouts and `check_invariants` are gone, the data checks are reduced to the schema and null tokens, and the CLI is now `dd-scrape bls discover|fetch`. See `packages/dd_scrape/README.md` for current behaviour.

Decisions drawn from the four scout docs in `docs/` (checked 2026-11-03, release `2025A01`, i.e. May 2025).

## 1. Source: the time.series flat files at `download.bls.gov/pub/time.series/oe/`

| Source | Coverage | Cost to pull everything | Verdict |
|---|---|---|---|
| API v2 (`api.bls.gov/publicAPI/v2`) | 2025 A01 only | 6,023,970 series. No key: 25 per query and 25 queries/day, about 241k queries, about 26 years. With a key: about 241 days. No discovery endpoint | **No.** At most a spot-check |
| **time.series flat files** | 2025 A01, every series plus all mapping tables | One GET per file, about 1.6 GB in total, a few minutes | **Yes (phase 1)** |
| `www.bls.gov/oes/special-requests/oesmYY*.zip` | May 1997-2025 history, as xlsx/xls | about 1.5 GB of spreadsheets, wide format, schema drift | **Deferred (phase 2)** |

The README asks for "all available timeseries" and for a package that "enumerates series". The OE time.series
database fits that exactly, and the flat files are the only bulk route into it. The API serves the same
single-year database and cannot enumerate it. The historical zips are a different product: wide spreadsheet
cross-sections with no series_id, sentinels `* ** # ~`, and different headers each year. They need xlsx/xls parsing
and their own schema work, so they get a separate `oesm` module later, not this one (see Risks).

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
  `dd_src_modified_at` for the table. See `ces-extraction-plan.md` §6.)*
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

- "All OEWS data" might be meant to include history (1997-2024). That would be a phase-2 `oesm` module, which needs a calamine/xlsx dependency and per-year header maps.
- BLS may change the listing HTML, the padding, or the tokens. The strict casts and the exact schema check fail loudly when that happens, and they never null silently.
- Rate limiting or Akamai blocks. We stay sequential with a 1 s gap, send a contact UA, and fail fast on 403.
