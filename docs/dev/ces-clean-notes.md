# CES clean notes (input to the `lake.bls.data` CES tables)

Findings from stage 1 (understand) that bear on cleaning `lake.bls.raw.ce_*` into friendly tables. No schema is decided
here: sections 2 and 6 are candidates and open questions for the prototype and schema stages. Semantics live in the
[CES knowledge base](../knowledge-base/bls/ces/README.md); this file only records what a transformation must get
right. Everything marked "checked" was run against the lake copy holding the files stamped 2026-11-06 13:30 GMT (first
release of October 2026 data, `dd_extracted_at` 2026-11-09). SAE (`sm_*`) is out of scope.

## 1. The raw material, as verified

| Fact | Checked value |
|---|---|
| `ce_data_0_allcesseries` | 8,403,729 rows; `(series_id, year, period)` unique; years 1939-2026; one `dd_src_modified_at` |
| `ce_series` | 22,049 rows, `series_id` unique, = `'CE' \|\| seasonal \|\| industry_code \|\| data_type_code` on every row; `(seasonal, industry_code, data_type_code)` unique. 11,027 `S`, 11,022 `U` |
| Joins | Every data `series_id` is in `ce_series` and vice versa; every `industry_code` (850), `supersector_code` (22), `data_type_code` (41), `seasonal` (2), `period` (13) resolves. `left(industry_code, 2) = supersector_code` always. The id never needs parsing |
| Catalogue span | `begin_*`/`end_*` equal the first/last monthly data row on all 22,049 series. `end_year` is 2026 everywhere; `end_period` `M10` on 1,549 series, `M09` on 20,498, `M08` on 2 |
| Gaps inside a span | None, except two absent rows: `CEU00000000C2` 1982 `M05`, `CEU00000000C3` 1981 `M02`. Quarterly types (`19`, `20`, `25`, `36`, `37`) have rows only at `M03`/`M06`/`M09`/`M12` |
| `period` | `M01`-`M12` 8,079,868 rows; `M13` (annual average) 323,861 rows, `U` only, exactly the series-years with 12 monthly rows (none for 2026, none for data type `24`) |
| Nulls | `value` null on 3,902 rows = footnote `A` exactly (2025 `M10` real earnings `12`/`13`/`31`/`32`, 3,900 rows; `C1` 2025 `M10`; `C2` 2025 `M09`). No other nulls, no sentinel numbers. One legitimate zero (`04`/`58`, `U`); negatives only in `26` (402 rows) |
| Footnotes on data | null 8,374,274; `P` 23,593 (2026 `M09` 22,045 + `M10` 1,548); `A` 3,902; `B` 1,950; `E` 7; `D` 2; `E,F` 1. Comma-separated list possible |
| Footnotes on series | `I` on 8,272 `S` series (1,612 employment, 6,660 other), null elsewhere |
| Precision | Values are exact decimals as printed: employment x 1,000 is integral on every row; nothing has more than 2 decimals. Employment is whole thousands on 21 industries (levels 0-2, `31000000`, `32000000`, `90910000`, `90920000`, `90930000`), one decimal elsewhere |
| `ce_industry` | 850 rows; `industry_name` unique; `selectable` always true; `sort_sequence` 1-850 unique; `naics_code` plain digits on 703, `-` on 37, lists/partials on 110 |
| S and U twins | 11,008 (industry, data type) pairs exist in both forms with identical spans, except `90919999`/`01` (`S` from 1975 `M01`, `U` from `M03`). 19 pairs are `S` only, 14 `U` only (8 residential/nonresidential AE splits, `24` x 2, `C1`, `C2`, `C3`, `RR`) |

Size of the obvious shapes:

| Shape | Rows |
|---|---:|
| Long, monthly (`period` <> `M13`) | 8,079,868 |
| Wide, monthly: one row per (industry, seasonal, month), measures as columns | 808,868 |
| Wide, monthly, `S` and `U` side by side: one row per (industry, month) | 405,671 |
| Wide, annual averages: one row per (industry, year), `U` only | 33,152 |

Rows by measure family (series; monthly rows; `M13` rows): employment `01`/`06`/`10` 3,760; 1,781,836; 72,912. Hours and
nominal earnings `02`-`04`, `07`-`09`, `11`, `15`, `30`, `33` 6,326; 2,180,654; 86,978. Real earnings 3,900; 1,336,596;
53,314. Aggregates and indexes `16`, `17`, `34`, `35`, `56`-`58`, `81`-`83` 8,038; 2,770,502; 110,509. Special (`19`-`26`,
`36`, `37`, `C1`-`C3`, `RR`) 25; 10,280; 148.

A wide monthly row is sparse by construction: of the 405,669 `U` rows (403,199 `S`), 116,084 hold one measure (AE only) and 58,011
two (AE and women); the fullest hold 27-28.

## 2. Candidate content for the friendly table(s)

Should contain:

- **One row per industry x month x adjustment**, key `(industry_code, date or year+month, seasonally adjusted flag)`.
  `seasonal` must be in the key or be the column split; never collapsed.
- **A real month column** (first of the month as a `Date`, or `year` + `month` Int8). The reference period is the pay
  period including the 12th.
- **Industry labels next to codes**: `industry_code`, `industry_name`, `supersector_code`, `supersector_name`,
  `display_level`, `naics_code` (verbatim, with `-` handled deliberately: it is a sentinel, not a NAICS code).
- **Measures as typed, self-describing columns** (the OEWS pattern: one `Mapping[column, data_type_code]`). The 6
  estimated measures per employee group are the core: employment (`01`, `06`, `10`), average weekly hours (`02`, `07`),
  average hourly earnings (`03`, `08`), overtime hours (`04`, `09`). Average weekly earnings (`11`, `30`) and the real
  earnings (`12`, `13`, `31`, `32`) are what people quote, so keep them even though they are derived.
- **A preliminary flag** (`P` on any measure in the row) and the lineage pair. `dd_src_modified_at` is the only vintage
  marker and must survive.
- **Nullable measures only**; null = "BLS published no number for this industry/month/measure" (not published for the
  industry, before the series starts, not yet released, or the 2025 lapse).

Should not contain (or only after a deliberate decision, section 6):

- `M13` rows mixed with months. Annual averages are a different grain (and are not simple means, section 3): separate
  table or leave out.
- Quarterly averages (`19`, `20`, `25`, `36`, `37`) and the 3-month average change (`26`): 13 `S` series on 5 aggregate
  industries, recomputable from the monthly columns, stored at a different frequency.
- Diffusion indexes (`21`-`24`, 8 series) and collection/response rates (`C1`-`C3`, `RR`, 4 series): they are attached to
  an industry code but are not measures of that industry (a diffusion index is over component industries; the rates
  describe the survey). As columns they would be null on all but 1-2 industries and invite misuse.
- `selectable` (always true), `series_title` (redundant, up to 242 chars), `series_id` (13 chars x 40 measures; it is
  reconstructible, document the recipe instead), `ce_period`/`ce_seasonal` labels.
- A computed parent column, unless the tree is hand-audited (section 3, trap 3).

## 3. Traps a naive transformation falls into

1. **Summing across industries.** Only `display_level = 2` (11 supersector totals) partitions total nonfarm (exact in
   all 1,054 months, `S` and `U`). Every other level over- or under-counts (March 2025 `U`: level 3 = 140,644, level 4 =
   162,414, level 5 = 141,457 against 157,540 thousand). `05`, `06`, `07`, `08` overlap each other; `40` is the sum of
   `41`-`44`; `30` of `31` + `32`. The README of the clean table needs a "which rows add up" section like OEWS's.
2. **Summing `S` and `U`**, or treating one as a fallback for the other. They are two estimates of the same thing.
3. **Deriving a parent from `display_level` + `sort_sequence`.** The nearest-preceding-lower-level rule puts all 11
   supersectors (including goods-producing ones and government) under `08`, puts `06`/`08` under `00` instead of `05`,
   puts `90919999` under the Postal Service and the 4-digit specialty-trade groups under `20238002`. Alternative
   aggregates overlap their siblings (`20238001`/`2`, `202381-901`/`2`, `31336001`, `65620001`, `55523150`), and 24 parents
   have published children covering only part of them. BLS's true parent ("Next Highest Published Level") exists only
   on [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm), which is not in the lake. Detail:
   [series_id_and_classifications.md](../knowledge-base/bls/ces/series_id_and_classifications.md#display_level-and-sort_sequence).
4. **Treating `M13` as a 13th month** (date parse of `M13`, or including it in a monthly mean or sum). And recomputing
   it as a simple mean: right for employment, wrong for hours and earnings (annual AWH is employment-weighted, AHE
   hours-weighted; a simple mean of AWE is off by up to $118.87, AWH by up to 2.8 hours; checked).
5. **Assuming the latest month is complete.** October 2026 exists for 175 of 850 industries (AE) and for no real
   earnings series. `max(date)` over the table is not the latest month of most series; a cross-section at the global
   maximum silently drops about 80% of industries. An absent month is "not yet published", never zero.
6. **Filtering or casting by footnote equality.** `footnote_codes` can be `E,F`. And `P` is not on every latest-month
   row (the `C1`/`C2` rate rows have none), so "preliminary = latest two months" and "preliminary = has `P`" differ on
   those series.
7. **Units.** Employment and the aggregates are in thousands (thousands of jobs, hours, dollars); a column named
   `employment` holding `159293.0` will be read as jobs. Indexes have different bases (AE 2007 = 100, PE 2002 = 100).
   Real earnings are 1982-84 dollars with different deflators for AE (CPI-U) and PE (CPI-W), and for `S` and `U`.
8. **Pivoting data types with numeric casts.** `data_type_code` includes `C1`, `C2`, `C3`, `RR`; all codes are strings
   with leading zeros.
9. **Pivoting quarterly types into monthly rows** makes columns that are non-null only every third month and look
   like missing data.
10. **Reading measure absence as a data problem.** Government (`90`), `00` and `07` have employment only (`01`, `10`);
    234 industries have AE only; overtime exists only in manufacturing; AE hours and earnings start 2006 `M03`, PE
    measures 1939-1990, women 1959-1964+. `publishing_status` says which set an industry has.
11. **Keeping history across builds.** Unlike OEWS, a CES upload replaces every value of every series (monthly
    revisions, concurrent seasonal adjustment, the February benchmark, reconstructions back to 1990). A per-year
    delete + insert that keeps rows from an earlier vintage would mix vintages inside one series. The honest default is
    full replace of the table from one raw vintage; the build should assert the data and series tables share one
    `dd_src_modified_at` (true today: all `ce_*` except the static `ce_period`/`ce_seasonal` carry 2026-11-06 13:30).
12. **Null real earnings for October 2025** (and its knock-on: 2025 `M13` real earnings are 11-month averages, footnote
    `B`). These nulls are permanent and must not fail a "no nulls in a published cell" check; the reconcile check has
    to count rows, as `values_reconcile` does for OEWS, or treat footnote `A` explicitly.
13. **`naics_code` as a join key.** `-` on 37 rows, `part 238`, `21221,3,9`, `3361,2,3`. Only 703 rows are a plain code.
14. **Float noise.** Raw `value` is DOUBLE; converting thousands to jobs needs `round(value * 1000)` before an integer
    cast (integral to within float error on every row, checked).

## 4. Reference figures a correct pipeline must reproduce

All checked equal in the lake copy (vintage 2026-11-06). They are vintage-bound: after the next release the September
and October 2026 figures and all `S` values can change, and after 2027-02-05 so can everything from April 2025 (`U`) and
2022 (`S`). The benchmark-article March 2025 `U` levels are the most durable (stable until a later reconstruction).

**Employment Situation, October 2026, [Table B-1](https://www.bls.gov/news.release/empsit.t17.htm)** (thousands; AE `01`):

| Industry (`industry_code`) | `U` Oct 2025 | `U` Oct 2026 (p) | `S` Oct 2025 | `S` Aug 2026 | `S` Sep 2026 (p) | `S` Oct 2026 (p) |
|---|---:|---:|---:|---:|---:|---:|
| Total nonfarm (`00000000`) | 159,355 | 160,277 | 158,408 | 159,068 | 159,128 | 159,293 |
| Total private (`05000000`) | 135,666 | 136,624 | 135,018 | 135,724 | 135,802 | 135,961 |
| Manufacturing (`30000000`) | 12,606 | 12,693 | 12,603 | 12,649 | 12,662 | 12,681 |
| Retail trade (`42000000`) | 15,444.5 | 15,516.6 | 15,438.0 | 15,482.6 | 15,495.3 | 15,501.3 |
| Health care and social assistance (`65620000`) | 23,547.2 | 24,052.5 | 23,485.8 | 23,929.7 | 23,949.5 | 24,004.6 |
| Leisure and hospitality (`70000000`) | 16,916 | 16,956 | 16,948 | 16,964 | 16,977 | 16,964 |
| Federal (`90910000`) | 2,747 | 2,684 | 2,748 | 2,681 | 2,678 | 2,677 |

**[Table B-1a](https://www.bls.gov/web/empsit/ceseeb1a.htm)** (`S`, thousands): Logging (`10113300`) Oct 2025 38.6, Oct
2026 39.1; Specialty trade contractors (`20238000`) 5,215.7 and 5,281.0; residential (`20238001`) 2,368.2 and 2,332.4;
nonresidential (`20238002`) 2,847.5 and 2,948.6 (residential + nonresidential = total: 5,215.7 and 5,281.0); Motor
vehicles and parts (`31336001`) 955.6 and 965.5.

**[Table B-3](https://www.bls.gov/news.release/empsit.t19.htm)** (`S`, AE average hourly earnings `03` / weekly earnings `11`):

| Industry | AHE Oct 2025 | AHE Oct 2026 (p) | AWE Oct 2025 | AWE Oct 2026 (p) |
|---|---:|---:|---:|---:|
| Total private (`05000000`) | 36.85 | 38.00 | 1,260.27 | 1,307.20 |
| Manufacturing (`30000000`) | 35.87 | 37.24 | 1,434.80 | 1,508.22 |
| Retail trade (`42000000`) | 25.72 | 26.55 | 769.03 | 801.81 |
| Leisure and hospitality (`70000000`) | 23.01 | 23.90 | 589.06 | 609.45 |

**[March 2025 benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)** (`U`, AE, March 2025, thousands): total
nonfarm 157,540 (`S`: 158,377); total private 133,646; goods-producing 21,284; service-providing 136,256; private
service-providing 112,362; mining and logging 615; construction 8,049; manufacturing 12,620 (durable 7,831,
nondurable 4,789); trade, transportation, and utilities 28,554 (wholesale 6,040.6, retail 15,301.8, transportation
and warehousing 6,612.3, utilities 599.5); information 2,856; financial activities 9,145; professional and business
services 22,220; private education and health services 27,231; leisure and hospitality 16,406; other services 5,950;
government 23,894. The 11 supersectors sum to 157,540.

**From the lake only (no BLS page fetched; use as regression values, not as external truth):** `U` annual averages
(`M13`) of total nonfarm AE: 1939 30,645; 2000 132,011; 2019 150,905; 2020 142,186; 2024 157,693; 2025 158,457. Total
private AE AHE 2025 36.45, AWH 34.3, AWE 1,248.86; PE AHE 2025 31.35. Women, total nonfarm, 2025: 79,151.

Structural identities worth turning into checks (all hold on this vintage): row count of the long monthly input =
number of non-null-or-footnote-`A` measure cells in the wide output; `00` = `05` + `90`, `05` = `06` + `08`, `07` = `08` +
`90`, `30` = `31` + `32` (exact for AE and women in every month, `S` and `U`); sum of `display_level` 2 = `00` (exact); `40` = `41420000` + `42000000` + `43000000` + `44220000` within 0.5;
`11` = `02` x `03` and `30` = `07` x `08` within half a cent.

## 5. External documentation read

| Source | Used for |
|---|---|
| [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Annual-average formulas, index bases, deflators, which `S` series aggregate, raking of residential/nonresidential specialty trades, summary series (motor vehicles and parts, health care) |
| [HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm) | Precision (exhibit 1: 18 whole-thousand series), start dates (AE hours and earnings 2006; PE hours and earnings monthly since 1964), revision cycle |
| [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) (last modified 2025-02-07) | "Next Highest Published Level" (true parent), ownership column, availability codes `A`-`H`, `O`/`P`/`T`. Note it lists a multi-NAICS industry once per NAICS code (`31-336001` three times) |
| [Benchmark article, March 2025](https://www.bls.gov/web/empsit/cesbmart.htm) | Reference levels; reconstructions (`55521000`, `55522110`, `55522100`, `55522000` back to 1990); no series-structure change at the 2025 benchmark |
| Employment Situation tables B-1, B-1a, B-3 (2026-11-06) | Reference figures |

Not re-fetched this stage (already cited and summarised in the knowledge base): `ce.txt`, the CES FAQ, the seasonal
adjustment and birth-death pages, the 2025 lapse page, NAICS 2022 conversion pages.

## 6. Open questions for the prototype and schema stages

1. **One table or several?** Candidates: (a) `ces_monthly`, wide, key `(date, industry_code, seasonally_adjusted)`,
   808,868 rows; (b) the same with `S` and `U` as paired columns, 405,671 rows but twice the columns; (c) a small wide
   table plus `ces_annual` (33,152 rows, `U` only). (a) + optional annual table mirrors OEWS most closely.
2. **Which measures become columns?** All 28 monthly per-industry types (`01`-`17`, `30`-`35`, `56`-`58`, `81`-`83`) or the
   core 16 (employment, hours, earnings, overtime, weekly and real earnings) with aggregates and indexes left out as
   recomputable to rounding? The aggregates/indexes are 2.77M of the 8.08M monthly rows.
3. **Employment unit.** Keep BLS thousands (matches every BLS table; Float64) or convert to jobs (Int64, exact; matches
   `oews_*` and QCEW, removes the "thousands" trap)? Same question for aggregate hours and payrolls.
4. **Diffusion indexes and survey rates.** Drop, or a tiny separate table? They do not fit an industry-measure grid.
5. **Parent / roll-up columns.** None, a hand-audited `parent_industry_code`, or just flags (`is_supersector_total` =
   `display_level` 2; an "alternative aggregate" flag for the 13 overlapping codes)? A hand-written fix list goes stale
   at the next NAICS revision; the nearest-preceding rule is wrong for at least 30 rows today.
6. **`naics_code`.** Verbatim text, null instead of `-`, or also a parsed list? QCEW joins need plain codes (703 rows).
7. **Seasonal series footnote `I`** ("adjusted independently", 8,272 `S` series): expose as a boolean? It tells the user
   the `S` value is not a component of its `S` parent.
8. **Preliminary flag per row or per measure?** In a wide row all monthly measures share the release, so one flag is
   exact today, except real earnings (released later, absent rather than flagged).
9. **Lapse footnotes** (`A`, `B`, `D`, `E`, `F`): `A` is fully described by the null; `B`/`D` only touch `M13`; `E`/`F` only
   the rate series. If rates and annual averages are out, no lapse flag is needed in the monthly table.
10. **Write strategy and history.** Full replace per build (recommended, trap 11) versus keeping vintages keyed by
    `dd_src_modified_at` (a different, much larger product). OEWS's per-year delete + insert does not transfer.
11. **Month representation.** `Date` (first of month) versus `year` + `month`. The reference period is a pay period,
    so a date is a label, not an instant.
