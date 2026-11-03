# BLS CES State and Metro Area flat files (`/pub/time.series/sm/`)

Source: <https://download.bls.gov/pub/time.series/sm/> (README: [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt), dated 2015-03-24 and partly wrong; see Oddities).
Observed 2026-11-03. All files `Last-Modified: Tue, 20 Oct 2026 14:00:00 GMT` unless noted. Companion to [`bls-oews-flat-files.md`](bls-oews-flat-files.md).

## Access rules (re-verified on `sm`)

| Behaviour | Detail |
|---|---|
| User-Agent | `Mozilla/5.0` gets **403**; `duckdata-scout (cd@mallard.fish)` gets 200. |
| Range | `-r 0-99` on `sm.industry` returns `200` + full 14,684 bytes. Ignored. |
| If-Modified-Since | `sm.series` with IMS = its Last-Modified gives **304**. Use it. |
| Content-Length | Present on `HEAD` for every file (incl. 547 MB `AllData`). On `GET`, files over a few hundred KB come back without it (`sm.series` did). |
| ETag | `"0b0dd4b9b60dd1:0"` on every file stamped 2026-10-20; `sm.period` (2020) has a different one. It tracks mtime, so it is no use per file. |

## Directory listing (97 files + `arcsm/`)

| File | Bytes | Modified | Content |
|---|---:|---|---|
| `sm.data.1.AllData` | 546,929,070 | 2026-10-20 | All series, all years (see Partitioning) |
| `sm.data.0.Current` | 333,273,430 | 2026-10-20 | All series, **2006 to present** (not "year-to-date" as README says) |
| `sm.data.<n>[a-c].<State>` x61 | 1,356,316 (VirginIslands) to 28,059,107 (5c.California) | 2026-10-20 | One state, all years; sum 546,744,619 |
| `sm.data.54.TotalNonFarm.All` | 39,319,728 | 2026-10-20 | supersector 00, all areas, all years |
| `sm.data.55.TotalNonFarmStateWide.All` | 5,870,621 | 2026-10-20 | supersector 00, statewide only |
| `sm.data.56..76.<Supersector>.Current` x21 | 3,074,574 (60.MiningAndLogging) to 36,563,075 (76.Government) | 2026-10-20 | One supersector, all areas, **2007 to present**; 54..76 sum 344,801,378 |
| `sm.series` | 1,880,196 | 2026-10-20 | 22,927 series (metadata) |
| `sm.industry` | 14,684 | 2026-10-20 | 310 rows |
| `sm.area` | 12,644 | 2026-10-20 | 433 rows |
| `sm.txt` | 18,150 | 2015-03-24 | README |
| `sm.data_type` | 819 | 2026-10-20 | 13 rows |
| `sm.state` | 809 | 2026-10-20 | 55 rows (53 states/territories + `00` All States + `99` All MSAs) |
| `sm.contacts` | 585 | 2017-11-30 | Prose, not a table |
| `sm.supersector` | 566 | 2026-10-20 | 22 rows |
| `sm.period` | 419 | 2020-05-29 | 13 rows (M01-M13); byte-identical to `ce.period` |
| `sm.seasonal` | 79 | 2018-10-12 | `S`, `U`; byte-identical to `ce.seasonal` |
| `sm.footnote` | 58 | 2026-10-20 | `C` Correction, `P` Preliminary |
| `arcsm/` | 57 files, 172 MB `sm.data.ARC.0.Current` + per-state | 2005-03-03 | Frozen SIC-era archive; see Oddities |

State file splits: `5a/5b/5c.California` and `45a/45b/45c.Texas` (Origin-1995 / 1996-2004 / 2005-), `10a/b.Florida`, `23a/b.Michigan`, `33a/b.NewYork`, `39a/b.Pennsylvania` (Origin-2004 / 2005-). File number is an index, **not** the FIPS code (e.g. `3.Arizona` is state `04`, `40.PuertoRico` is `72`). Full per-file sizes: the listing HTML.

## File format

- Tab-separated, header row, **CRLF**, ASCII only (no non-ASCII bytes in `sm.area`/`sm.industry`), no quoting needed (`quote_char=None`).
- `sm.series` and `sm.data.*`: `series_id` right-padded to 30 chars (header too: `"series_id                     "`); data `value` left-padded to 12 (`"       value"`, `"        42.2"`). Strip header names and values.
- **`sm.period` is the odd one**: LF endings (no CR), header `period mm month` (README says `period, period_abbr, period_name`), `mm`/`month` right-padded (`"JAN  "`, `"January             "`).
- Empty `footnote_codes` is an empty field (polars null). In `sm.series` it is empty for all 22,927 rows.
- All code columns are zero-padded strings (`state_code` `01`, `area_code` `00000`, `industry_code` `00000000`): read as `pl.String`, never int.

## Column layouts

| File | Columns (in order) |
|---|---|
| `sm.series` | `series_id, state_code, area_code, supersector_code, industry_code, data_type_code, seasonal, benchmark_year, footnote_codes, begin_year, begin_period, end_year, end_period` |
| `sm.data.*` | `series_id, year, period, value, footnote_codes` |
| `sm.area` | `area_code, area_name` |
| `sm.state` | `state_code, state_name` |
| `sm.supersector` | `supersector_code, supersector_name` |
| `sm.industry` | `industry_code, industry_name` |
| `sm.data_type` | `data_type_code, data_type_text` |
| `sm.period` | `period, mm, month` |
| `sm.seasonal` | `seasonal_code, seasonal_text` |
| `sm.footnote` | `footnote_code, footnote_text` |

## `series_id` composition (20 chars, verified for all 22,927 rows)

`SM` + seasonal(1) + state_code(2) + area_code(5) + industry_code(**8**, not 6) + data_type_code(2). Example `SMU01266207072200001`.
`supersector_code` is **not** a separate slice: it always equals `industry_code[:2]` (verified all rows). Concatenating the series columns reproduces `series_id` exactly; `series_id` is unique.

| Fact (from `sm.series`) | Value |
|---|---|
| `seasonal` | `U` 20,207; `S` 2,720 |
| `data_type_code` | `01` 18,405; `02`/`03`/`11` 966 each; `26` 537; `07`/`08`/`30` 314 each; `06` 137; `21`-`24` 2 each |
| SA-only types | `26` (3-month avg change) and `21`-`24` (diffusion indexes) are always `S` |
| `area_code` | 433 codes, all in `sm.area`. `00000` = Statewide (used by every state; 8,396 series); every other area belongs to exactly one `state_code`. Join key for area names is `area_code` alone; natural geo key is `(state_code, area_code)`. |
| `state_code 00/99` | 8 series total: `00`/`00000` and `99`/`99999`, data types `21`-`24`, supersector `00` |
| `benchmark_year` | `2025` for every row |
| `begin_year` | 1939 (46 series: `U`, type `01`, total nonfarm) to 2015; 18,009 start 1990 |
| `begin_period` | `M01` 22,350; `M04` 558 (type `26` starts April); `M02` 19 |
| `end_year`/`end_period` | `2026`/`M09` for every series |
| Orphans | none: every code in `sm.series` exists in its mapping file and every mapping row is used |

## Partitioning and supersets

| Claim | Evidence |
|---|---|
| `AllData` = union of the 61 state files + the 8 `state 00/99` diffusion-index series | Size: 546,744,619 (states) - 60 x 72-byte headers + 2 x 94,387 bytes (the 1,716 rows / 4 series of state `00` measured in the first 3 MB of `AllData`; `99` assumed same) = 546,929,073 vs actual 546,929,070 (3-byte gap, probably fewer footnote letters on the `99` series; not verified). The first 26,418 Alabama rows of `AllData` are byte-identical to `sm.data.1.Alabama`. |
| State files exclude state `00`/`99` | `AllData` starts with `SMS00000000000000021`; state files start at their own FIPS. |
| `sm.data.0.Current` = `AllData` filtered to `year >= 2006` | First series starts 2006 in `Current`, 1991 in `AllData` (inferred from 3 MB head only). |
| `54`..`76` are cuts by `supersector_code` (= `industry_code[:2]`), all states incl. `00` | Heads of 54/56/57/76 contain one supersector each; 56-76 start 2007, 54 starts 1990/1991 (includes types `21`-`24`, `26`). |
| Data files are sorted by `series_id`, then `year`, `period` | Observed in all heads; VI file: 0 duplicate `(series_id, year, period)`. |

**Consequence:** download `sm.data.1.AllData` only (or the 61 state files, ~same bytes, smaller retries). Every other data file is a redundant view.

## Values, periods, footnotes (from full `sm.data.49.VirginIslands`, 24,658 rows, + 3 MB heads)

- `period`: `M01`-`M12` monthly, `M13` annual average. `M13` appears **only on `U` series** (1,295 rows, none on `S`). No `Q`/`S` periods despite README.
- No gaps: for every VI series, the count of monthly rows equals the months from `begin` to `end`. Oct 2025 (the federal shutdown month) **is present** in sm (unlike `ce`, which has shutdown footnotes `A`/`B`/`D`/`E`/`F`).
- `value`: always numeric in all sampled data, no `-` suppression marker seen. Decimals: 1 for employment (`01`,`06`,`26`) and hours (`07`); 2 for earnings (`03`,`08`,`11`,`30`). Type `26` can be negative (`-0.2`). Max width 7 chars in VI. Parse as `Float64`.
- `footnote_codes` in data: empty, `P` (latest month, e.g. 2026 M09 on all 54 VI series) or `C` (e.g. 2024 M07 diffusion indexes). Mapping file defines only `C`, `P`.

## sm vs ce (for a shared parser)

| Aspect | `sm` | `ce` |
|---|---|---|
| `series_id` | 20 chars, padded to **30** | 13 chars (`CE` + seasonal + industry(8) + data_type(2)), padded to **17** |
| Series columns | `series_id, state_code, area_code, supersector_code, industry_code, data_type_code, seasonal, benchmark_year, footnote_codes, begin_year, begin_period, end_year, end_period` | `series_id, supersector_code, industry_code, data_type_code, seasonal, series_title, footnote_codes, begin_year, begin_period, end_year, end_period` |
| Data columns | `series_id, year, period, value, footnote_codes` | identical |
| Data-type map | file `sm.data_type` | file `ce.datatype`; both columns `data_type_code, data_type_text` (OEWS uses `datatype_code`/`datatype_name`) |
| Industry map | `industry_code, industry_name` | `industry_code, naics_code, publishing_status, industry_name, display_level, selectable, sort_sequence` (`naics_code` can be `-`) |
| Footnotes | `C`, `P` | `A, B, D, E, F, I, P` (several about the 2025 shutdown) |
| `period`, `seasonal` | byte-identical files | byte-identical files |
| Text case | `sm.data_type`: Title Case (`All Employees, In Thousands`) | `ce.datatype`: UPPER (`ALL EMPLOYEES, THOUSANDS`) |

Shared design: one data-file schema (`series_id, year, period, value, footnote_codes`) with a per-database `series_id` pad width; per-file explicit `pl.Schema` for series/mapping files; identical code paths for `period`/`seasonal`/`footnote`.

## Oddities / README errors

- README: `industry_code` length 8 is right, but it lists PR as state `43` and VI as `52`. Actual codes are **`72` and `78`** (`52`/`43` are file indexes or the old SIC-era codes).
- README file names differ from the real ones: `TotalNonFarmStatewide` vs **`TotalNonFarmStateWide`**, `PrivateServiceProviding` vs **`PrivateSevcProviding`**, `MiningandLogging` vs **`MiningAndLogging`**, `LeisureandHospitality` vs **`LeisureAndHospitality`**, `New Hampshire` vs **`NewHampshire`** (no spaces in any real name). Discover names from the listing, never the README.
- README describes `sm.series` `footnote_codes` and Q/S periods; neither occurs.
- `arcsm/` (2005-03-03): SIC-based archive, **18-char** `series_id` (`SMU520000000000001`), LF endings, unpadded header, footnote field is a single space, **no series or mapping files**. Not joinable to current codes.
- `sm.contacts` is prose: skip it, or store it as text.
