# BLS CES National flat files (`/pub/time.series/ce/`)

Source: <https://download.bls.gov/pub/time.series/ce/> (README: [`ce.txt`](https://download.bls.gov/pub/time.series/ce/ce.txt)).
Observed 2026-11-03. Data/series/mapping files `Last-Modified: Wed, 14 Oct 2026 12:30:00 GMT` (listing shows local
`10/14/2026 7:30 AM`) unless noted. Latest observation in this vintage: 2026 M09 (M08/M09 flagged `P`).

## Access rules (verified)

| Behaviour | Detail |
|---|---|
| User-Agent | Default curl UA gets **403**; `duckdata-scout (cd@mallard.fish)` gets 200. |
| HEAD | Always returns `Content-Length` (used for every size below). |
| GET, identity | Files over a few tens of KB (`ce.industry` 58 KB and up) arrive with **no Content-Length**: HTTP/1.1 `Transfer-Encoding: chunked`, HTTP/2 just no length. Tiny files (`ce.footnote`, `ce.supersector`) do send it. |
| GET, `Accept-Encoding: gzip` | **Honoured** (unlike what `bls-oews-flat-files.md` says; `oe.industry` gzips too now). Response has `Content-Encoding: gzip` **and a Content-Length**, on HTTP/1.1 and 2. `ce.data.0.AllCESSeries`: 47,548,217 B gzip vs 352,073,266 B raw (7.4x). `ce.series`: 204,838 vs 3,941,924. Decompressed bytes `cmp`-identical to the identity body. |
| Range | `-r 0-1023` returns `200` + full body (ignored). |
| ETag | `"094bcbad75bdd1:0"` shared by every file from the 2026-10-14 drop; useless per file. |
| If-Modified-Since | Honoured on GET and HEAD (exact `Last-Modified` gives **304**, one hour earlier gives 200), also with gzip. A *later* date gives 304 too (2026-11-08, `oe.release`: +1 s and +1 day), so a 304 means "not newer", not "the same upload". |

## Directory listing (64 files)

Non-data files:

| File | Bytes | Modified (listing) | Rows excl. header |
|---|---:|---|---:|
| `ce.series` | 3,941,924 | 2026-10-14 | 22,049 |
| `ce.txt` | 59,091 | 2026-02-12 2:31 PM | README |
| `ce.industry` | 58,769 | 2026-10-14 | 850 |
| `ce.datatype` | 2,509 | 2026-10-14 | 41 |
| `ce.supersector` | 551 | 2026-10-14 | 22 |
| `ce.footnote` | 488 | 2026-10-14 | 7 |
| `ce.period` | 419 | 2019-11-01 9:22 AM | 13 |
| `ce.contacts` | 397 | 2007-02-07 11:59 AM | free text |
| `ce.seasonal` | 79 | 2018-10-11 8:03 AM | 2 |

Combined data files (all 2026-10-14):

| File | Bytes | Content (verified on downloaded files / samples) |
|---|---:|---|
| `ce.data.0.AllCESSeries` | 352,073,266 | Every series, full history; ~8.38M rows (42 B/row in an 8 MB sample of 190,459 rows). |
| `ce.data.01a.CurrentSeasAE` | 16,900,070 | All `S` series with datatype `01` (842 series, 402,357 rows, 1939-2026). |
| `ce.data.02b.AllRealEarningsAE` | 23,577,361 | Datatypes 12, 13 (README). Not downloaded. |
| `ce.data.03c.AllRealEarningsPE` | 34,657,655 | Datatypes 31, 32 (README). Not downloaded. |
| `ce.data.Goog` | 1,491,047 | 78 `S` series, datatypes 01/02/03/11, one per supersector (no `07`), 35,496 rows. |

Per-supersector files `ce.data.<SS><pkg>.<Name>.<Package>` (bytes; `a`=Employment, `b`=AllEmployeeHoursAndEarnings,
`c`=ProductionEmployeeHoursAndEarnings; all 2026-10-14):

| SS | Name in filename | a | b | c |
|---|---|---:|---:|---:|
| 00 | TotalNonfarm | 216,874 | - | - |
| 05 | TotalPrivate | 1,007,780 | 585,372 | 1,913,790 |
| 10 | MiningAndLogging | 2,163,509 | 2,319,017 | 4,117,931 |
| 20 | Construction | 4,837,171 | 7,341,749 | 11,930,759 |
| 30 | Manufacturing | 342,212 | 265,555 | 1,025,965 |
| 31 | ManufacturingDurableGoods | 10,195,943 | 16,365,581 | 22,167,653 |
| 32 | ManufacturingNondurableGoods | 5,069,697 | 6,317,855 | 7,573,007 |
| 40 | TradeTransportationAndUtilities | 223,889 | 194,015 | 592,805 |
| 41 | WholesaleTrade | 5,965,173 | 8,694,023 | 13,404,869 |
| 42 | RetailTrade | 7,009,743 | 10,819,025 | 15,570,929 |
| 43 | TransportationAndWarehousingAndUtilities | 4,350,203 | 6,376,613 | 8,476,163 |
| 50 | Information | 2,530,071 | 3,864,473 | 5,440,613 |
| 55 | FinancialActivities | 5,909,411 | 9,853,115 | 12,189,881 |
| 60 | ProfessionalBusinessServices | 9,336,181 | 13,523,573 | 21,790,997 |
| 65 | EducationAndHealthCare | 6,898,441 | 9,466,751 | 15,665,429 |
| 70 | LeisureAndHospitality | 4,401,137 | 7,148,567 | 10,106,177 |
| 80 | OtherServices | 5,024,401 | 7,534,931 | 11,302,265 |
| 90 | Government | 2,571,027 | - | - |

Grouping quirks: `05*` files also carry supersectors `06/07/08` (goods-producing, service-providing, private
service-providing); `43*` carries `44` (utilities). Each file mixes `S` and `U` series.

### Is `AllCESSeries` a superset? Yes.

- The 50 per-supersector files sum to 351,992,311 B; `AllCESSeries` is **80,955 B larger**. That gap (plus 49 extra
  headers) is ~2,000 rows, matching the 4 series that are in `AllCESSeries` only: `CEU00000000C1/C2/C3` (collection
  rates, 1981-) and `CEU05000000RR` (response rate, 2009-), absent from `00a`/`05a` (README section 2 confirms).
- The 8 MB head sample (427 series, sorted by `series_id`) was compared row-for-row with the subset files downloaded
  (`00a, 05a-c, 10a, 10c, 30a-b, 40a, 43a, 90a`): 205 overlapping series, 116,869 rows, **0 differences** either way.
- `01a`, `02b`, `03c`, `Goog` are cross-cutting re-slices of the same rows. Downloading `AllCESSeries` alone is complete.
- All files are sorted by `series_id, year, period`; no duplicate `(series_id, year, period)` keys in any file checked.

## File format

- Tab-separated, header line, **CRLF** line endings (except `ce.period`: **LF**), ASCII, no quoting needed (no `"` anywhere).
- `ce.series` and `ce.data.*`: `series_id` header and values right-padded with spaces to 17 chars (`"CES0000000001    "`);
  `value` header and values left-padded to 12 (`"       value"`, `"       29923"`). Strip both names and values.
- `ce.period`: `mm`/`month` values right-padded (`"JAN  "`, `"January             "`). Other mapping files unpadded.
- Empty `footnote_codes` is an empty field (polars: null). polars strips the `\r` itself (no `\r` leaked into last column).

## Column layouts (actual headers; README is wrong in places)

| File | Columns |
|---|---|
| `ce.series` | `series_id, supersector_code, industry_code, data_type_code, seasonal, series_title, footnote_codes, begin_year, begin_period, end_year, end_period` |
| `ce.data.*` | `series_id, year, period, value, footnote_codes` |
| `ce.industry` | `industry_code, naics_code, publishing_status, industry_name, display_level, selectable, sort_sequence` |
| `ce.datatype` | `data_type_code, data_type_text` |
| `ce.supersector` | `supersector_code, supersector_name` |
| `ce.footnote` | `footnote_code, footnote_text` |
| `ce.seasonal` | `seasonal_code, seasonal_text` |
| `ce.period` | `period, mm, month` (README says `period_abbr, period_name`) |

## `series_id` (13 chars after strip; verified for all 22,049 series)

| Pos | Len | Field | Values |
|---|---:|---|---|
| 1-2 | 2 | survey | `CE` |
| 3 | 1 | seasonal | `S` (11,027) / `U` (11,022) |
| 4-5 | 2 | supersector_code | 22 codes `00`..`90` (`ce.supersector`) |
| 4-11 | 8 | industry_code | starts with supersector; 850 codes, all in `ce.industry`, all used |
| 12-13 | 2 | data_type_code | 41 codes: `01`-`83` numeric **plus `C1, C2, C3, RR`** (not all digits) |

Each slice equals the matching `ce.series` column for every row; `series_id` is unique.

## Mapping-file facts

- `ce.datatype`: 41 codes. Quarterly averages `19, 20, 25, 36, 37` and diffusion/3-month change `21-23, 26` are `S` only;
  `24` (12-month diffusion) and `C1-C3, RR` are `U` only; all others come in S/U pairs.
- `ce.industry`: `naics_code` is free text: digits (`1133`), `-` (37 aggregates), lists (`21221,3,9`), `part 238`.
  `publishing_status` in `A, AO, AT, B, C, E, ET, G, H`; `display_level` 0-7; `selectable` always `T`.
- `ce.footnote`: `A` data unavailable (2025 lapse in appropriations), `B` 2025 annual average omits October (CPI),
  `D` 2025 annual average omits one observation, `E` impacted by 2025 lapse, `F` initial release of Oct 2025 data,
  `I` independently seasonally adjusted, `P` preliminary. README examples use lowercase `p`; data uses `P`.
- `ce.series.footnote_codes`: only empty (13,777) or `I` (8,272). Max `series_title` length 242 (README: 104).

## Periods and years

- `M01`-`M12` monthly; `M13` = annual average, **only on `U` series** (16,325 M13 rows in sample, 0 on `S`);
  `24` (12-month diffusion) has no M13. M13 exists through 2025 (last complete year).
- Quarterly datatypes store values at `M03, M06, M09, M12` only (e.g. `CES0000000025`).
- `ce.series` `begin_period` in `M01, M03, M04, M06`; `end_period` in `M07, M08, M09`; never `M13` despite README.
- `begin_year` 1939-2009 (1990: 10,418 series, 2006: 10,311, 1939: 108); `end_year` always 2026. Data years 1939-2026.

## Values, footnotes, missing data

- `value` after strip matches `^(-|-?\d+(\.\d+)?)$`. **Negative numbers exist** (datatype 26, e.g. `-17`), so
  suppressed must be tested as `== "-"` exactly, not "starts with `-`".
- `-` seen only at 2025 M10 for real-earnings datatypes `12, 13, 31, 32`, always with footnote `A` (shutdown).
- Data footnotes seen: `P` (2026 M08-M09), `A` (2025 M10), `B` (2025 M13). `D, E, F` defined but not seen in samples.
- Decimals: 0-2 dp per README (employment thousands 0 or 1 dp, hours 1 dp, earnings 2 dp). Max value seen 179,386,447.

## README (`ce.txt`) inaccuracies

1. Calls the big file `ce.data.0.ALLCESSeries`; actual `AllCESSeries`. Lists `31x.ManufacturingDurables`,
   `32x.ManufacturingNondurables`, `65x.PrivateEducationandHealthCare`; actual names in the table above.
2. Section 6 `ce.series` layout omits `footnote_codes`; `ce.industry` omits `selectable, sort_sequence`; `ce.period` header names wrong.
3. Says `begin/end_period` can be `M13`; never observed. Field lengths (title 104, series_id 17) describe padding, not content.
