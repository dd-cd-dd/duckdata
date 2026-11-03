# CES flat files (ce + sm): series_id and parsing spec

Sources: <https://download.bls.gov/pub/time.series/ce/> (README [`ce.txt`](https://download.bls.gov/pub/time.series/ce/ce.txt)) and
<https://download.bls.gov/pub/time.series/sm/> (README [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt)).
Probed 2026-11-03, polars 2.1. ce files Last-Modified 2026-10-14 12:30 GMT, sm files 2026-10-20 14:00 GMT (latest period 2026 M09, flagged `P`).
Method: all mapping files and both `*.series` files downloaded **in full**; large data files sampled as the first 2,000,000 bytes (last partial line dropped).
Companion to [oews-series-id-and-parsing.md](oews-series-id-and-parsing.md); HTTP facts there still hold.

## HTTP (re-checked)

| Fact | Observed |
|---|---|
| UA with contact email | 200; `If-Modified-Since: <Last-Modified>` -> **304** |
| HEAD | has `Content-Length`; GET of `ce.series` (3.9 MB) arrives with **no** `Content-Length` |
| ETag | shared by all files from the same publish (`"094bcbad75bdd1:0"` for ce.data.0 and ce.series): useless per file |
| Listing time zone | fixed UTC-5 again (`10/14/2026 7:30 AM` == `12:30 GMT`), so `LISTING_TZ` is right |
| `sm/` listing | contains a `<dir>` entry `arcsm/` (2005 archive, `sm.data.ARC.*`, SIC era): not matched by `LISTING_RE`, out of scope |

## Files

| DB | File(s) | Bytes | Rows (est.) | Notes |
|---|---|---:|---:|---|
| ce | `ce.data.0.AllCESSeries` | 352,073,266 | **~8.38 M** | every ce series, full history (README spells it `ALLCESSeries`; server: `AllCESSeries`) |
| ce | 50 per-supersector `ce.data.NNx.<Name>.<Group>` + `01a/02b/03c` + `ce.data.Goog` | 0.2-35 MB each | | x = `a` employment, `b` all-employee hours/earnings, `c` production-employee hours/earnings. Sampled 00a, 01a, 20a, Goog: every row is **identical** in AllCESSeries |
| ce | `ce.series` | 3,941,924 | 22,049 | exact |
| sm | `sm.data.1.AllData` | 546,929,070 | **~9.94 M** | every sm series, full history |
| sm | `sm.data.0.Current` | 333,273,430 | ~6.06 M | **not** "year-to-date" (sm.txt): same rows as AllData for `year >= 2006` (sample: 20,418 rows equal, 15,648 AllData-only rows all 1990-2005) |
| sm | 61 per-state `sm.data.N[abc].<State>` + 23 per-supersector `sm.data.54-76.*` | 1-39 MB each | | state split by era (`5a` origin-1995 ...); 56-76 are 2007-present |
| sm | `sm.series` | 1,880,196 | 22,927 | exact |

Row estimates agree two ways: bytes / mean line length (ce 42.0 B, sm 55.0 B) gives 8,381,913 / 9,943,658; summing
months between `begin_*` and `end_*` (+ M13 per completed year for `U`, /3 for quarterly datatypes) gives 8,387,208 / 9,943,746.
So **AllCESSeries + AllData are the complete pull; every other data file is a subset**.

Mapping files (exact row counts, excl. header):

| File | Rows | Header (exact) |
|---|---:|---|
| ce.datatype / sm.data_type | 41 / 13 | `data_type_code, data_type_text` (sm file name has an underscore) |
| ce.industry | 850 | `industry_code, naics_code, publishing_status, industry_name, display_level, selectable, sort_sequence` |
| sm.industry | 310 | `industry_code, industry_name` |
| ce.supersector / sm.supersector | 22 / 22 | `supersector_code, supersector_name` |
| ce.footnote / sm.footnote | 7 / 2 | `footnote_code, footnote_text` (ce: A B D E F I P; sm: C P) |
| ce.period / sm.period | 13 / 13 | `period, mm, month` (M01-M12, M13 = `AN AV` Annual Average) |
| ce.seasonal / sm.seasonal | 2 / 2 | `seasonal_code, seasonal_text` (S, U) |
| sm.state | 55 | `state_code, state_name` (00 All States, 72 Puerto Rico, 78 Virgin Islands, 99 All MSAs; sm.txt's 43/52 are stale) |
| sm.area | 433 | `area_code, area_name` (00000 Statewide, 99999 All MSAs, CBSA/NECTA codes) |

## Format

| Aspect | ce / sm |
|---|---|
| Separator / quoting | TAB; no quoted fields anywhere (0 `"` in titles/names), so `quote_char=None` for **every** file |
| EOL | CRLF, **except `ce.period` and `sm.period`: LF only** |
| Encoding | pure ASCII (0 non-ASCII bytes in titles/names) |
| `series_id` padding | ce: 13 chars right-padded to **17**; sm: 20 chars right-padded to **30** (header and values) |
| `value` padding | left-padded to 12 (header `␣×7value`) |
| Other padding | `ce.period`/`sm.period` `mm` and `month` are right-padded (`JAN␣␣`, `January␣...`). Nothing else |
| Empty `footnote_codes` | empty field. Always a single char where set |

## series_id layout (verified on all rows of both series files: 0 mismatches, 0 anti-join orphans either way, ids unique)

**ce** (13 chars): `CE S 05000000 01`, e.g. `CES0500000001`

| Slice | Len | Field | Mapping |
|---|---:|---|---|
| [0:2] | 2 | survey `CE` | |
| [2:3] | 1 | seasonal S/U (11,027 / 11,022) | ce.seasonal |
| [3:11] | 8 | industry_code (first 2 = supersector_code) | ce.industry, ce.supersector |
| [11:13] | 2 | data_type_code: digits **or `C1 C2 C3 RR`** (collection/response rates) | ce.datatype |

**sm** (20 chars): `SM S 01 00000 00000000 01`, e.g. `SMS01000000000000001`

| Slice | Len | Field | Mapping |
|---|---:|---|---|
| [0:2] | 2 | survey `SM` | |
| [2:3] | 1 | seasonal S/U (2,720 / 20,207) | sm.seasonal |
| [3:5] | 2 | state_code | sm.state |
| [5:10] | 5 | area_code (00000 = statewide: 8,396 series) | sm.area |
| [10:18] | 8 | industry_code (first 2 = supersector_code) | sm.industry, sm.supersector |
| [18:20] | 2 | data_type_code | sm.data_type |

Every data-file `series_id` sampled is in its `*.series` (0 orphans); data files are sorted by `series_id`, `(series_id, year, period)` unique.
sm: 486 distinct (state, area) pairs over 433 areas, 310 industries, 13 datatypes.

## Columns that differ from OEWS

| File | Difference |
|---|---|
| ce.series | `series_id, supersector_code, industry_code, data_type_code, seasonal, series_title, footnote_codes, begin_year, begin_period, end_year, end_period`. **No `benchmark_year`**, no area/state. `footnote_codes` null (13,777) or `I` (8,272). Title max 242 chars |
| sm.series | `series_id, state_code, area_code, supersector_code, industry_code, data_type_code, seasonal, benchmark_year, footnote_codes, begin_year, begin_period, end_year, end_period`. **Has `benchmark_year`** (all `2025`), **no `series_title`**, `footnote_codes` null on all 22,927 rows |
| ce.industry | `naics_code` is free text: `-` on 37 aggregate rows, else `236`, `part 238`, `21221,3,9`. `publishing_status` in A AO AT B C E ET G H. `display_level` 0-7, `selectable` always T, `sort_sequence` max 850 |

## Data values (data files)

| Fact | Observed |
|---|---|
| years | ce 1939-2026; sm 1939-2026 (DC `SMU11000000000000001` from 1939; most sm from 1990) |
| periods | M01-M13 only; M13 (annual avg) only on `U` series; quarterly datatypes 19/20/25/36/37 use only M03/M06/M09/M12 |
| non-numeric `value` | only `-`: 12 rows in the ce sample, all `2025 M10` with footnote `A` (2025 lapse in appropriations; real-earnings datatypes 12/13/31/32). None in sm samples |
| `value` null => footnote `A` | 0 exceptions. Not "iff": `P` (preliminary, latest 1-2 months) and sm `C` (correction) carry values |
| negative values | real (3-month average change dt 26, e.g. `-96`); compare `strip() == "-"`, never `startswith("-")` |
| decimals | by datatype: employment 0 (ce supersectors) or 1 (ce detail, all sm); hours 1; earnings 2; indexes / diffusion 1 |

Default inference would be wrong: `supersector_code, industry_code, data_type_code, state_code, area_code` -> Int64 (leading zeros; `C1`/`RR` would break the read), `benchmark_year`/years -> Int64, `value` -> String.

## Recommended read (tested on every sample file, strict casts, 0 errors)

The `oews.scan_table` pattern carries over unchanged: read all String, strip header names, strip each value, null-token, strict-cast.

```python
lf = pl.scan_csv(
    src,
    separator="\t",
    quote_char=None,
    infer_schema=False,
    with_column_names=lambda cols: [c.strip() for c in cols],
    empty_string_is_null=False,
    truncate_ragged_lines=False,
    raise_if_empty=True,
)
# per column: e = pl.col(c).str.strip_chars(); pl.when(e != token).then(e) for nullable; .cast(dtype, strict=True)
```

| File | `pl.Schema` (after cleaning) | Nullable (token) |
|---|---|---|
| ce.data.*, sm.data.* | `series_id: String, year: Int16, period: String, value: Float64, footnote_codes: String` | value (`-`), footnote_codes (``) |
| ce.series | `series_id, supersector_code, industry_code, data_type_code, seasonal, series_title, footnote_codes: String; begin_year: Int16; begin_period: String; end_year: Int16; end_period: String` | footnote_codes (``) |
| sm.series | `series_id, state_code, area_code, supersector_code, industry_code, data_type_code, seasonal: String; benchmark_year: Int16; footnote_codes: String; begin_year: Int16; begin_period: String; end_year: Int16; end_period: String` | footnote_codes (``) |
| ce.industry | `industry_code, naics_code, publishing_status, industry_name: String; display_level: Int8; selectable: Boolean; sort_sequence: Int16` | naics_code (`-`) |
| ce.datatype, sm.data_type | `data_type_code, data_type_text: String` | |
| ce/sm .footnote, .seasonal, .supersector; sm.state, sm.area, sm.industry | `<x>_code: String, <x>_name or _text: String` | |
| ce.period, sm.period | `period, mm, month: String` (values must be stripped) | |

## What oews.py would mishandle

| oews.py | CES reality |
|---|---|
| `BASE_PATH = "/pub/time.series/oe/"`, cache `.cache/bls/oe` | two dirs, `ce/` and `sm/`; parametrise by database |
| `OeTable` Literal of 12 names | ce has 55 data files, sm 86; listing names have **no spaces** (`sm.data.30.NewHampshire`) unlike sm.txt. Default to `AllCESSeries`/`AllData` and treat the rest as known-but-skipped subsets |
| `DEFAULT_TABLES` drops `Current` as byte-identical | ce has no `Current`; `sm.data.0.Current` is a **non-identical** 2006+ subset |
| `SERIES_ID_LAYOUT`, `SERIES_ID_LEN = 25`, `parse_series_id` (survey `OE`, N/S/M, isalnum) | ce 13 chars (CE+S+ind8+dt2), sm 20 chars (SM+S+st2+area5+ind8+dt2); rebuild check must use these slices |
| `PERIODS = ("A01",)`, `begin/end_period` checks | M01-M13 |
| `DATA_FOOTNOTES` 4/5/8 and "value null **iff** footnote" | value null => `A`; `P`/`C`/others coexist with values. Use one-way check |
| `SERIES_FOOTNOTES` 1/2/3 | ce.series: `I` only; sm.series: always null |
| datatype mapping named `datatype_code/datatype_name` | `data_type_code/data_type_text`; sm file is `sm.data_type` |
| `quote_char='"'` for oe.occupation | no quoted files in CES; `quote_char=None` everywhere |
| industry mapping has no sentinel | ce.industry `naics_code = "-"` must be nulled or it pollutes a "code" column |
| Ragged-line pass counts `\t` per line | still valid; note `ce.period`/`sm.period` are LF (polars handles both) |
