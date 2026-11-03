# BLS OEWS flat files (`/pub/time.series/oe/`)

Source: <https://download.bls.gov/pub/time.series/oe/> (README: [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt)).
Observed 2026-11-03. All files `Last-Modified: Fri, 15 May 2026 14:00:00 GMT` unless noted.

## Access rules (verified)

| Behaviour | Detail |
|---|---|
| User-Agent | Required. Default curl UA and `Mozilla/5.0` get **HTTP 403**. `duckdata-scout (cd@mallard.fish)` gets 200. |
| Range requests | `Accept-Ranges: bytes` is advertised but **ignored**: `-r 0-4095` returns `200` + the full body. You cannot sample or resume. |
| Compression | `Accept-Encoding: gzip` is ignored; bodies are served uncompressed. |
| ETag | Identical (`"030991e73e4dc1:0"`) for every file. Not usable per file; use `Last-Modified` + `Content-Length` (available via `HEAD`). |
| `oe.statetype` | Does not exist (404). |

## Directory listing

| File | Bytes | Rows (excl. header) | Content |
|---|---:|---:|---|
| `oe.series` | 1,261,438,980 | 6,023,970 | One row per series (metadata) |
| `oe.data.0.Current` | 331,509,758 | 6,023,970 | Observations |
| `oe.data.1.AllData` | 331,509,758 | 6,023,970 | **Byte-identical** to `Current` (`cmp` clean) |
| `oe.occupation` | 263,424 | 1,104 | Occupation map (UTF-8, has descriptions) |
| `oe.industry` | 25,417 | 444 | Industry map |
| `oe.area` | 21,915 | 583 | Area map |
| `oe.txt` | 12,751 | - | README (dated, partly wrong; see Oddities) |
| `oe.contacts` | 3,154 | - | Contacts (2021-03-31) |
| `oe.sector` | 1,184 | 21 | Sector map |
| `oe.footnote` | 851 | 6 | Footnote map |
| `oe.datatype` | 528 | 17 | Datatype map |
| `oe.areatype` | 90 | 3 | Areatype map |
| `oe.seasonal` | 79 | 2 | Seasonal map (2018-10-12) |
| `oe.release` | 44 | 1 | `2025A01  May 2025` |

## File format (all files)

- Tab-separated, first line is a header, **CRLF** line endings, no quoting (titles contain `,` and `"`-like chars; read with `quote_char=None`).
- Mapping files: plain, no padding.
- `oe.series` / `oe.data.*`: header and values are **space-padded**: `series_id` is right-padded to 30 chars (`"series_id                     "`), `value` is left-padded to 12 (`"       value"`, `"       75070"`). Strip both header names and values.
- Empty `footnote_codes` is an empty field (polars reads it as null).
- README claims "separated by spaces" for series/data; actually tabs.

## Column layouts

| File | Columns (in order) |
|---|---|
| `oe.series` | `series_id, seasonal, areatype_code, industry_code, occupation_code, datatype_code, state_code, area_code, sector_code, series_title, footnote_codes, begin_year, begin_period, end_year, end_period` |
| `oe.data.*` | `series_id, year, period, value, footnote_codes` |
| `oe.area` | `state_code, area_code, areatype_code, area_name` |
| `oe.areatype` | `areatype_code, areatype_name` |
| `oe.datatype` | `datatype_code, datatype_name` |
| `oe.industry` | `industry_code, industry_name, display_level, selectable, sort_sequence` |
| `oe.occupation` | `occupation_code, occupation_name, occupation_description, display_level, selectable, sort_sequence` (README omits `occupation_description`; it is empty for aggregate rows) |
| `oe.sector` | `sector_code, sector_name` |
| `oe.footnote` | `footnote_code, footnote_text` |
| `oe.seasonal` | `seasonal_code, seasonal_text` |
| `oe.release` | `release_date, description` |

## `series_id` composition (25 chars, verified for all 6,023,970 rows)

| Pos (1-based) | Len | Field | Values |
|---|---:|---|---|
| 1-2 | 2 | survey | `OE` |
| 3 | 1 | seasonal | `U` only |
| 4 | 1 | areatype_code | `N` national, `S` state, `M` metro/nonmetro |
| 5-11 | 7 | area_code | `0000000` nat; `SS00000` state; `00CCCCC` metro (CBSA); `SS000NN` nonmetro (e.g. `7200006`) |
| 12-17 | 6 | industry_code | `000000`, `000001`, NAICS-ish digits, sector codes like `11--12`, OEWS codes `9993xx` |
| 18-23 | 6 | occupation_code | 6-digit SOC without hyphen (`000000` = all occupations) |
| 24-25 | 2 | datatype_code | `01`-`17` |

`"OE" + seasonal + areatype + area + industry + occupation + datatype == series_id` for every row. `state_code`
and `sector_code` are extra series-file columns, **not** in the id. Metro `state_code` often differs from the
area prefix (2,550,391 M rows), since metro area codes start with `00`.

## Series counts

| areatype | series | areas | industries | occupations | datatypes |
|---|---:|---:|---:|---:|---|
| N | 2,017,155 | 1 | 444 | 1,104 | 01-15 |
| S | 635,936 | 54 | 1 (`000000`) | 852 | 01-17 |
| M | 3,370,879 | 528 | 1 (`000000`) | 847 | 01-17 |
| **Total** | **6,023,970** | 583 | | | |

Industry detail exists only nationally. Datatypes 16/17 (per-1,000 jobs, location quotient) exist only for S/M.

## Datatypes (`oe.datatype`)

`01` Employment, `02` Employment RSE %, `03` Hourly mean, `04` Annual mean, `05` Wage RSE %,
`06`-`10` Hourly p10/p25/median/p75/p90, `11`-`15` Annual p10/p25/median/p75/p90, `16` Employment per 1,000 jobs, `17` Location quotient.
Precision (README): annual wages and employment are integers (employment rounded to 10), hourly wages 2 dp, RSE 1 dp.

## Years / periods

- Every series has `begin_year=end_year=2025`, `begin_period=end_period=A01`; every data row is `year=2025, period=A01`.
- **One observation per series.** The flat files hold only the latest release (May 2025). No history.
- `A01` = annual (May reference period). `oe.release` = `2025A01  May 2025`.
- The v2 API agrees: `https://api.bls.gov/publicAPI/v2/timeseries/data/OEUN000000000000000000001?startyear=2015&endyear=2025` returns only `2025/A01 = 155495730`, "No Data Available" for 2015-2024.

## Footnotes and missing values

| code | text (abridged) | where | rows |
|---|---|---|---:|
| 1 | Detailed occupations do not sum to totals; excludes self-employed | series | 370,172 |
| 2 | Annual wage = hourly x 2,080 | series | 2,221,032 |
| 3 | RSE explanation | series | 740,344 |
| 4 | Hourly/annual wage not published for non-year-round occupations | data | 98,946 |
| 5 | Wage >= $115.00/hr or $239,200/yr (top-coded) | data | 4,338 |
| 8 | Estimate not released | data | 88,052 |

- Codes 6 and 7 do not exist. Each row has at most one code (no multi-code strings seen).
- `value` is `-` in exactly 191,336 data rows, **always with footnote 4, 5 or 8**. Every other value parses as float (range 0.0 to 155,495,730; max 9 chars after strip).
- Series-level footnotes (1-3) are explanatory, data-level footnotes (4, 5, 8) explain `-`.

## Oddities a parser must handle

1. Padded header names and values in `oe.series` / `oe.data.*` (strip, then rename).
2. CRLF endings; `\r` must not leak into the last column.
3. `-` as missing marker, paired with a footnote code: map to a typed "suppressed" reason, not a bare null.
4. Codes that look numeric (`01`, `000000`, `0010180`) must stay strings; `industry_code` also contains `11--12`-style sector codes.
5. `oe.occupation` is UTF-8 with curly quotes/apostrophes/`‐`; other files ASCII.
6. `oe.data.1.AllData` == `oe.data.0.Current`; download only one.
7. README is stale: wrong separator description, missing `occupation_description`, lists no `oe.contacts`, wrong id breakdown in section 5 (omits areatype).

## Historical data (outside this directory)

Prior years are distributed as zipped spreadsheets, e.g. `https://www.bls.gov/oes/special-requests/oesm24nat.zip`
(HEAD: 200, `application/x-zip-compressed`, 282,052 bytes). Not part of the time.series DB; not investigated further.
