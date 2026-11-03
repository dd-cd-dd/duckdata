# OEWS flat files: series_id and parsing spec

Source: <https://download.bls.gov/pub/time.series/oe/> (layout doc: `oe.txt` in that dir).
Probed 2026-11-03 against release `2025A01` ("May 2025"), all files Last-Modified 2026-05-15, polars 2.1.0.

## HTTP behaviour (download.bls.gov)

| Fact | Observed |
|---|---|
| No `User-Agent` | **403** |
| `Range: bytes=0-2000000` | **ignored**: 200 + full body (despite `accept-ranges: bytes`), so a resumed download is impossible; a retry has to fetch the whole file again |
| `If-Modified-Since: <Last-Modified>` | **304** (works); `If-None-Match` etag returns 200 (does not work) |
| `Accept-Encoding: gzip` | honoured (oe.occupation 263 KB -> 77 KB) |
| Encoding / EOL | UTF-8 (only oe.occupation has non-ASCII: curly quotes); CRLF, which polars strips on its own |
| `oe.data.0.Current` vs `oe.data.1.AllData` | **byte-identical** (`cmp`), 331,509,758 B each. Download only one |

## Files, sizes, exact row counts (full files, not extrapolated)

| File | Bytes | Rows | Header (tab-separated, exact) |
|---|---|---|---|
| oe.series | 1,261,438,980 | 6,023,970 | `series_id␣×22` `seasonal` `areatype_code` `industry_code` `occupation_code` `datatype_code` `state_code` `area_code` `sector_code` `series_title` `footnote_codes` `begin_year` `begin_period` `end_year` `end_period` |
| oe.data.0.Current | 331,509,758 | 6,023,970 | `series_id␣×22` `year` `period` `␣×7value` `footnote_codes` |
| oe.occupation | 263,424 | 1,104 | occupation_code, occupation_name, occupation_description, display_level, selectable, sort_sequence |
| oe.industry | 25,417 | 444 | industry_code, industry_name, display_level, selectable, sort_sequence |
| oe.area | 21,915 | 583 | state_code, area_code, areatype_code, area_name |
| oe.sector | 1,184 | 21 | sector_code, sector_name |
| oe.footnote | 851 | 6 | footnote_code, footnote_text |
| oe.datatype | 528 | 17 | datatype_code, datatype_name |
| oe.areatype / oe.seasonal / oe.release | 90 / 79 / 44 | 3 / 2 / 1 | `*_code, *_name` / `seasonal_code, seasonal_text` / `release_date, description` |

Also in the dir: `oe.txt` (docs) and `oe.contacts`, neither of which is data.

**Whitespace:** `series_id` (header and values) is right-padded to 30 chars, and `value` (header and values) is left-padded to 12. No other column has leading or trailing whitespace. Header names have to be stripped.

## Polars inference vs. correct dtype

| Column | Inferred (default) | Correct | Why |
|---|---|---|---|
| state_code, area_code, occupation_code, datatype_code, footnote_code | Int64 | String | leading zeros (`00`, `0011500`, `01`) |
| series.industry_code | Int64 (first 100 rows) | String | `11--12`-style codes appear later; the read would fail or corrupt |
| series.footnote_codes | Int64 | String | it is a code, not a number |
| begin_year / end_year / data.year | Int64 | Int16 | always 2025 |
| value | String | Float64 | `-` sentinel and padding |
| display_level | Int64 | Int8 | range 0-5 (industry), 0-3 (occupation) |
| sort_sequence | Int64 | Int16 | max 1103 |
| selectable | String | Boolean (`== "T"`) | always `T` |

## Value / footnote semantics (oe.data)

| Fact | Count |
|---|---|
| distinct `year, period` | 1: `2025, A01` (series begin = end = 2025 A01 for all rows; the API also returns "No Data" for 2015-2024) |
| non-numeric `value` tokens | only `-` (padded: `␣×11-`): 191,336 rows |
| `value` is null **iff** `footnote_codes` is non-null | 4 = hourly/annual-only wage (98,946), 8 = not released (88,052), 5 = top-coded >= $115/hr (4,338) |
| series.footnote_codes | null / 1 / 2 / 3 (series-level notes, a different set from the data-level codes) |
| decimals by datatype | 01,04,11-15: 0; 02,05: 1; 03,06-10,17: 2; 16: 3 |

So the null in `value` is meaningful: the footnote code says why the value is absent. Keep both columns.

## series_id layout (25 chars, verified on all 6,023,970 rows)

`OE U M 0010180 000000 000000 01`, e.g. `OEUM001018000000000000001`

| Slice (0-based) | Len | Field | Matches series column | Mapping file |
|---|---|---|---|---|
| [0:2] | 2 | survey `OE` | n/a | n/a |
| [2:3] | 1 | seasonal (`U` only) | seasonal | oe.seasonal |
| [3:4] | 1 | areatype `M`/`N`/`S` | areatype_code | oe.areatype |
| [4:11] | 7 | area_code | area_code | oe.area |
| [11:17] | 6 | industry_code | industry_code | oe.industry |
| [17:23] | 6 | occupation_code | occupation_code | oe.occupation |
| [23:25] | 2 | datatype_code | datatype_code | oe.datatype |

The series columns `state_code` and `sector_code` are **not** in the id. state_code agrees with oe.area for every row.
For every slice and mapping above: 0 mismatches against the series columns, 0 anti-join orphans in either direction, data ids = series ids exactly (no duplicates), and the file is sorted by series_id.

| areatype | series | areas | industries | occupations |
|---|---|---|---|---|
| M (metro/nonmetro) | 3,370,879 | 528 | 1 (000000) | 847 |
| N (national) | 2,017,155 | 1 | 444 | 1,104 |
| S (state) | 635,936 | 54 | 1 | 852 |

## Recommended read (tested, polars 2.1)

`schema=` with clean names **fails**. Polars 2 validates the header against it (`SchemaError ... extra names: ["series_id␣…", "␣…value"]`), and `with_column_names` does not help. `null_values="-"` also misses the padded token. Instead, read everything as String, strip the header names, and cast strictly in one `with_columns`:

```python
strip_names: Callable[[list[str]], list[str]] = lambda cols: [c.strip() for c in cols]
data: pl.LazyFrame = pl.scan_csv(
    path,
    separator="\t",
    quote_char=None,
    infer_schema=False,
    with_column_names=strip_names,
    truncate_ragged_lines=False,  # every row has 5 / 15 fields; raise if not
).with_columns(
    pl.col("series_id").str.strip_chars_end(),
    pl.col("year").cast(pl.Int16),
    pl.col("value").str.strip_chars().replace("-", None).cast(pl.Float64),  # strict: any new token raises
)
```

Then check that `collect_schema()` equals the schema below. The same pattern works for oe.series (strip `series_id`; cast years to Int16).
**Exception, oe.occupation:** 6 `occupation_description` fields are RFC-4180 quoted with `""` escapes, so use the default `quote_char='"'` there. 274 descriptions are empty, and `empty_string_is_null=True` makes them null.

| File | Recommended `pl.Schema` (after cleaning) |
|---|---|
| oe.data.* | `series_id: String, year: Int16, period: String, value: Float64, footnote_codes: String` |
| oe.series | `series_id, seasonal, areatype_code, industry_code, occupation_code, datatype_code, state_code, area_code, sector_code, series_title, footnote_codes: String; begin_year: Int16; begin_period: String; end_year: Int16; end_period: String` |
| oe.area | `state_code, area_code, areatype_code, area_name: String` |
| oe.industry | `industry_code, industry_name: String; display_level: Int8; selectable: Boolean; sort_sequence: Int16` |
| oe.occupation | `occupation_code, occupation_name, occupation_description: String; display_level: Int8; selectable: Boolean; sort_sequence: Int16` |
| oe.datatype / footnote / sector / areatype / seasonal | `<x>_code: String, <x>_name or _text: String` |
| oe.release | `release_date: String` (`2025A01` = year + period), `description: String` |

`period` stays a String: in Python, `Literal["A01"]` documents it. Do not use `pl.Enum`, because it would break on a new period code.

## What "series identifier" in `raw/<series-identifier>.parquet` should mean

| Option | Files | Size (zstd) | Verdict |
|---|---|---|---|
| one parquet per `series_id` | 6,023,970 | ~2 KB each (1-row file 1,957 B), ~12 GB and 6 M inodes for 24 MB of data | **not sane** |
| per BLS file (`oe.data.0.Current`, `oe.series`, mappings) | ~10 | data 24.3 MB, series 34.7 MB | **recommended** |
| per areatype prefix `OEUM/OEUN/OEUS` | 3 | 24 MB split 56% / 33% / 11% by rows | optional, adds little |

Sink timing: data 0.4 s, series 0.95 s, peak RSS 2.3 GB with `sink_parquet` (streaming).
Via the API, 6 M series means at least 240 k requests (unregistered: 25 series per query; registered: 50 per query and 500 queries per day), so the API cannot do a bulk pull. See <https://www.bls.gov/developers/api_faqs.htm>.

Use the BLS **time.series file stem** as `<series-identifier>`: `raw/oe.data.0.Current.parquet`, `raw/oe.series.parquet`, `raw/oe.area.parquet`, and so on. `series_id` stays a column.
