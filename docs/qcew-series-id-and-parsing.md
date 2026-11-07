# QCEW (en): series_id and parsing spec

Observed 2026-11-07, polars 2.1. Companion to [ces-series-id-and-parsing.md](ces-series-id-and-parsing.md).

## Headline: there is no `/pub/time.series/en/` any more

| Probe (UA with contact email) | Result |
|---|---|
| `GET https://download.bls.gov/pub/time.series/en/` (and `en`, `EN/`, `en/en.txt`, `en/en.series`) | **HTTP 404** (IIS "File or directory not found"); `ce/` on the same host is 200 |
| [`/pub/time.series/`](https://download.bls.gov/pub/time.series/) listing | 64 entries `ap ... ws`, **no `en`** |
| [`overview.txt`](https://download.bls.gov/pub/time.series/overview.txt) (LABSTAT list of databases) | EN **not listed** (CE, OE, SM are) |
| `/pub/time.series/compressed/tape.format/` | no `en`/`cew` tape (cena, cpi, eesm, laus, lneu, nd, pc, wd, wp only) |
| Wayback CDX for `download.bls.gov/pub/time.series/en/*` | 19 listing snapshots 2019-11-15 .. 2022-10-01, **none after**. Every snapshot lists only 3 zips, all dated 10/15/2019 |
| Public Data API v1 `ENU0400010010` | **200**, data through **2026 M03 (`P`)**: EN still exists as a LABSTAT *database*, just not as flat files |

So the BLS time.series flat files for QCEW were frozen at 2019-10-15 (data to 2019 M03) and then withdrawn
(after 2022-10, before today). The existing engine cannot fetch EN: `discover(EN)` would raise on the 404.
QCEW's live bulk distribution is the CEW CSV product on `data.bls.gov` (section "Live source" below).

## Archived EN layout (for the record; read from Wayback copies)

Last listing ([snapshot 2022-10-01](https://web.archive.org/web/20221001013840/https://download.bls.gov/pub/time.series/en/)):

| File | Bytes (zip) | Member | Uncompressed | Rows (est.) |
|---|---:|---|---:|---:|
| `en_meta.zip` | 87,847 | 7 mapping files (dated 2019-10-11) | 342 KB | exact below |
| `en_series.zip` | 418,933,239 | `en.series` (ZIP64) | **4,805,927,091** (central dir) | **~24.5 M** series (195.9 B/line) |
| `en_data.zip` | 1,519,911,389 | `en.data.1.AllData` (ZIP64) | ~14.7 GB (9.66x sample ratio) | **~340 M** rows (42.8 B/line) |

Method: `en_meta.zip` downloaded whole; first 5,000,000 B of each big zip inflated as a raw deflate stream
(56.4 MB / 48.3 MB of TSV, all of state `01` Alabama: 287,711 series, 1,128,848 data rows). Zip names use `_`,
so `is_data_file` (`en\.data\.[A-Za-z0-9.]+`) would match none of them and `file_schema` would reject all three.

### Mapping files (all exact)

All TAB, CRLF, ASCII, **0 `"` characters**, no padding, no blank or `-` tokens in any column.

| File | Rows | Header (exact) | Notes |
|---|---:|---|---|
| en.area | 4,537 | `area_code, area_title, display_level, selectable, sort_sequence` | `01000` "Alabama -- Statewide", counties "Autauga County, Alabama" (commas, harmless unquoted) |
| en.industry | 2,497 | `industry_code, industry_title, display_level, selectable, sort_sequence` | codes 2-6 chars: `10`, `101`, `1011`, NAICS |
| en.owner | 7 | `owner_code, owner_title, ...` | 0 Total Covered, 1 Federal, 2 State, 3 Local, 5 Private, 8 Total Government, ... |
| en.size | 10 | `size_code, size_title, ...` | 0 all sizes, 1-9 size classes |
| en.state | 55 | `state_code, state_title, ...` | |
| en.type | 5 | `type_code, type_title, ...` | 1 All Employees, 2 Establishments, 3 Total Wages (thousands), 4 Avg Weekly Wage, 5 Avg Annual Pay |
| en.footnote | 2 | `footnote_code, footnote_text` | `ND` Not Disclosable, `P` Preliminary (**2-char code**) |

Unlike ce/sm the name column is `<x>_title`, not `<x>_name`/`_text`. `display_level` 1-digit, `selectable` all `T`,
`sort_sequence` <= 4 digits. No `en.period`, `en.seasonal`, `en.datatype` files.

### en.series

Header: `series_id␣×8, area_code, type_code, size_code, owner_code, industry_code, state_code, series_title,
footnote_codes, begin_year, begin_period, end_year, end_period` (`series_id` right-padded to 17 in header and values).
`footnote_codes` empty on all sampled rows; titles 92-170 chars, contain commas, no quotes or tabs.

**series_id** (13-17 chars, variable because the industry code is): `EN U 01001 1 0 5 10 23`, e.g. `ENU0100010010`

| Slice | Len | Field | Mapping |
|---|---:|---|---|
| [0:2] | 2 | survey `EN` | |
| [2:3] | 1 | seasonal: `U` only (no seasonal file) | |
| [3:8] | 5 | area_code ([3:5] = state_code) | en.area, en.state |
| [8:9] | 1 | type_code (1-5) | en.type |
| [9:10] | 1 | size_code (0 on all but 36 sampled series) | en.size |
| [10:11] | 1 | owner_code (0 1 2 3 5 8 seen) | en.owner |
| [11:] | 2-6 | industry_code | en.industry |

Verified on all 287,711 sampled series: 0 slice mismatches with the columns, 0 anti-join orphans against all 6
mapping files, ids unique, all prefix `ENU`.

### en.data.1.AllData

Header `series_id␣×8, year, period, ␣×7value, footnote_codes` = the shared `DATA_SCHEMA` names exactly.
`series_id` padded to 17, `value` left-padded to 12. Sorted by `series_id`, `(series_id, year, period)` unique,
every sampled id in en.series.

| Fact | Observed (sample) |
|---|---|
| years | 2001-2019 |
| period domain by type | 1 Employees `M01`-`M13`; 2/3/4 `Q01`-`Q05` (`Q05` = annual); 5 Avg Annual Pay `A01` only |
| begin/end_period (en.series) | begin `A01 M01 M04 M07 M10 M13 Q01-Q05`; end `A01 M03 M13 Q01 Q05` |
| `value = '-'` | **436,662 / 1,128,848 (38.7%)**, every one footnoted `ND` or `ND,P`; 0 exceptions both ways |
| other non-numeric values | none. No decimals, no negatives; max 93,007,888 |
| `footnote_codes` | `''` 689,753; `ND` 436,377; `P` 2,433; **`ND,P` 285** (comma-joined, up to 4 chars) |

### Engine dry run on the archived TSVs

The engine's exact expression chain (strip, `NULL_TOKENS`, T/F -> Boolean, strict cast) over every sample:
**0 cast errors**. `DATA_SCHEMA` fits `en.data.1.AllData` as-is. Recommended fixed schemas:

| File | `pl.Schema` | Nullable |
|---|---|---|
| en.area / industry / owner / size / state / type | `<x>_code: String, <x>_title: String, display_level: Int8, selectable: Boolean, sort_sequence: Int16` | none |
| en.footnote | `footnote_code, footnote_text: String` | none |
| en.series | `series_id, area_code, type_code, size_code, owner_code, industry_code, state_code, series_title, footnote_codes: String; begin_year: Int16; begin_period: String; end_year: Int16; end_period: String` | footnote_codes |
| en.data.1.AllData | `DATA_SCHEMA` | value (`-`), footnote_codes (``) |

## Live source: CEW CSV files on data.bls.gov

From [downloadable-data-files.htm](https://www.bls.gov/cew/downloadable-data-files.htm) (page modified 2026-08-28) and the
[Open Data Access](https://www.bls.gov/cew/additional-resources/open-data/home.htm) CSVs.

| URL | Bytes | Last-Modified |
|---|---:|---|
| `https://data.bls.gov/cew/data/files/2025/csv/2025_qtrly_singlefile.zip` | 286,989,289 (member `2025.q1-q4.singlefile.csv`, 2,199,294,955 B) | 2026-08-21 |
| `.../2025/csv/2025_annual_singlefile.zip` | 62,799,396 | 2026-08-21 |
| `.../2026/csv/2026_qtrly_singlefile.zip` (Q1 2026) | 68,947,328 | 2026-08-21 |
| `.../1990/csv/1990_qtrly_singlefile.zip` | 72,252,163 | 2015-05-06 |
| `.../2025/csv/2025_qtrly_by_industry.zip` | 461,142,020 | 2026-08-21 |
| `https://data.bls.gov/cew/data/api/2025/1/area/US000.csv` (open data; **last 5 years only**) | 914,014 | 2026-08-21 |
| `https://data.bls.gov/cew/doc/titles/{area,industry,ownership,size,agglevel}/<x>_titles.csv` | 344 K / 164 K / 230 / 445 / 2.7 K | 2024-09-06 / 2022-08-31 / ... |

HTTP on `data.bls.gov` (a different host from `download.bls.gov`): HEAD gives `Content-Length` and `Last-Modified`;
`Accept-Ranges: bytes`; **per-file ETag** (`"df25e-6598e2932ad31"`); gzip honoured; directory index `/cew/data/files/` is **403**
(no listing to discover from: URLs are built from year/quarter).

### CSV format (2025 singlefile sample: first 38.1 MB = 254,843 rows; API slice; all title files)

| Aspect | Observed |
|---|---|
| Separator / quoting | **comma**, RFC-4180: header and every string field `"`-quoted, numbers bare (`"01000","0","10",...,162589,...`). Needs `quote_char='"'`, `separator=","` |
| EOL / encoding | CRLF; ASCII; no padding |
| Shape | **wide, 42 columns, no series_id**: `area_fips, own_code, industry_code, agglvl_code, size_code, year, qtr, disclosure_code`, 8 level cols (`qtrly_estabs, month1_emplvl, month2_emplvl, month3_emplvl, total_qtrly_wages, taxable_qtrly_wages, qtrly_contributions, avg_wkly_wage`), `lq_disclosure_code` + 8 `lq_*` (Float, `1.00`), `oty_disclosure_code` + 16 `oty_*_chg / _pct_chg` (negatives, decimals) |
| Blank tokens | **`disclosure_code` `''` 100,306, `N` 150,482, `-` 4,055**; `lq_disclosure_code` `''` 100,044 / `N`; `oty_disclosure_code` `''` 92,663 / `N`. No blank in any other column; 0 non-numeric tokens in the 33 numeric columns |
| Suppression | `N` rows carry **`0`** in every employment/wage column (estabs still published): zero means suppressed, not zero |
| Row estimate | 149.5 B/row -> **~14.7 M rows per year** (2025 quarterly), 1990-2026 ~37 files |
| `area_titles.csv` | 9,458 rows but only 4,809 codes: **4,649 rows duplicated byte-for-byte**; a uniqueness check would fail |
| `industry_titles.csv` | titles prefixed by the code (`"10 Total, all industries"`); 1 value has a trailing space |
| ownership/size/agglevel | header quoted, code bare (`0,"Total Covered"`) |

## What the existing engine would mishandle

| Engine assumption | EN / QCEW reality |
|---|---|
| `REMOTE_ROOT / prefix` on `download.bls.gov` | `en/` is 404; live data is on `data.bls.gov/cew/...` |
| `discover` parses an IIS listing | no listing: 404 (en) or 403 (`/cew/data/files/`) |
| one plain/gzip TSV per URL; polars reads it | archived EN and all CEW bulk files are **zip** (ZIP64 for EN); polars `scan_csv` does not read zip |
| `is_data_file`: `<prefix>.data.*` | archived names are `en_data.zip` etc.; CEW names `YYYY_qtrly_singlefile.zip` |
| `separator="\t"`, `quote_char=None` unless `db.quoted` | CEW is comma-separated and quoted everywhere |
| `NULL_TOKENS` `{value: '-', footnote_codes: ''}` | archived EN fits. CEW: three `*_disclosure_code` columns need `''` as null token; suppressed numbers are `0`, not a token |
| `DATA_SCHEMA` / long `(series_id, year, period, value)` | archived EN fits. CEW is wide (42 cols, dims inline) and has no `series_id` |
| one table per file | CEW is one file per year (and per quarter/area/industry slice): 37+ singlefile tables, or a union the engine does not do |
| mapping `<x>_name` / `_text` | EN uses `<x>_title`; footnote codes are 2 chars and data footnotes can be `ND,P` |
| ETag useless, Range ignored | true for download.bls.gov; data.bls.gov has per-file ETags and honours Range |
