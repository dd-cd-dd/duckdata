# CES: Current Employment Statistics, National (BLS `ce`)

Semantics of the raw tables `lake.raw.bls.ces.*`. Throughout this knowledge base `ces.<table>` is short for `lake.raw.bls.ces.<table>` (`ces.series`), except `ces.monthly`, `ces.annual`, `ces.diffusion` and `ces.collection_rates`, the clean tables `lake.data.bls.ces.*`; a `ce.` name (`ce.series`) is BLS's file. How the files are fetched and landed is in the [sourcing file](../../../sourcing/bls/CES_current_employment_statistics_national.md); field-by-field definitions are in the [data dictionary](ces_data_dictionary.md). Counts quoted here are from the files stamped 2026-11-10 13:30 UTC (the Real Earnings upload for October 2026) unless stated otherwise.

## What the dataset is

CES National is the national half of the Current Employment Statistics program, the monthly BLS payroll (establishment) survey behind the "nonfarm payrolls" figure of the Employment Situation release ([program home](https://www.bls.gov/ces/), [Handbook of Methods](https://www.bls.gov/opub/hom/ces/)).

| Aspect | Value |
|---|---|
| Unit of observation | One estimate per series per period: `ces.data_0_allcesseries` (`series_id`, `year`, `period`). A series is one (seasonal adjustment, industry, measure) combination, catalogued in `ces.series` |
| Measures | Jobs (all employees, women, production and nonsupervisory employees); average weekly hours, overtime hours, hourly and weekly earnings; and series derived from them: real earnings, aggregate hours and payrolls and their indexes, diffusion indexes, quarterly averages. Plus 4 survey collection and response rate series. 41 `data_type_code` values |
| Universe | Nonfarm payroll jobs. Excludes sole proprietors, the unincorporated self-employed, unpaid family and volunteer workers, farm workers, private-household workers and the military ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). Hours and earnings cover the private sector only |
| Source | Sample survey of about 119,000 businesses and government agencies, about 622,000 worksites ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)), benchmarked every year to a near-census count based on QCEW |
| Reference period | The pay period that includes the 12th of the month |
| Geography | United States only (50 states and DC). No sub-national detail; that is [SAE](../sae/README.md) |
| Industry | 850 CES industry codes built on NAICS 2022, in 22 overlapping supersectors. Government is defined by ownership. No occupation dimension |
| Time span | Monthly, 1939 to present for 108 series (aggregates); 1990 for most employment and production-employee series; March 2006 for all-employee hours and earnings. Annual averages on unadjusted series |
| Size | 22,049 series (11,027 seasonally adjusted, 11,022 not); 8,404,025 observations |
| Frequency | Two uploads a month (Employment Situation, then Real Earnings); every upload replaces the full history |

## Key semantics

### Identifiers

`series_id` is positional: `CE` + `seasonal` (1) + `industry_code` (8, of which the first 2 are `supersector_code`) + `data_type_code` (2), for example `CEU0800000003`. `ces.series` carries every component as a column, so the id never needs parsing. Anatomy, the hierarchy and the availability matrix are in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md). The essentials:

- `seasonal`: `S` adjusted, `U` not adjusted. Most series exist in both forms; they are two estimates of the same thing and must not be added.
- `supersector_code` values overlap: `00` = `05` + `90`; `05` = `06` + `08`; `07` = `08` + `90`; `30` = `31` + `32`; `40` = `41` + `42` + `43` + `44`. Summing across supersectors or across all `industry_code` values multiple-counts.
- `industry_code` is supersector + a 6-digit NAICS-based code. Some codes combine NAICS industries, and `ces.industry.naics_code` is free text (`21221,3,9`, `part 238`, or `-` on 37 rows: aggregates, including all 21 government rows). Wholesale trade and utilities totals are `41420000` and `44220000`, not `41000000`/`44000000`.
- `ces.industry.display_level` (0 to 7) with `sort_sequence` is print indentation, not a tree: there is no parent column, the nearest-preceding-row rule misplaces the top two levels and a few others, and some rows are alternative aggregates that overlap their siblings (`20238001`/`20238002`, `31336001`, `65620001`). Only `display_level` = 2, the 11 supersector totals, sums to total nonfarm. See [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#display_level-and-sort_sequence).
- `data_type_code` decides the unit of `value` and is not always numeric (`C1`, `C2`, `C3`, `RR`).
- `ces.industry.publishing_status` states which measures exist for an industry. Only all-employee counts exist for all 850 industries; 234 industries have nothing else. Government has only employment (`01`, `10`).

### Measures and derived values

Definitions, verification against the data, estimation and seasonal adjustment are in [methodology_and_comparability.md](methodology_and_comparability.md). AE = all employees, PE = production and nonsupervisory employees, EMP = the matching employment series.

| `data_type_code` (AE / PE) | Meaning, unit | Definition |
|---|---|---|
| `01` / `06`, `10` (women) | Jobs, thousands | Jobs, not people: anyone paid for any part of the pay period including the 12th, counted once per payroll |
| `02` / `07` | Average weekly hours (AWH) | Hours paid, including overtime and paid leave / employees |
| `04` / `09` | Average weekly overtime hours | Manufacturing only |
| `03` / `08` | Average hourly earnings (AHE), dollars | Gross regular payroll / hours paid. Includes overtime pay; excludes benefits, irregular bonuses, employer payroll taxes. Not a wage rate |
| `11` / `30` | Average weekly earnings, dollars | AWH x AHE |
| `15` / `33` | AHE excluding overtime, dollars | AHE x AWH / (AWH + overtime hours / 2); manufacturing only |
| `13` / `32`, `12` / `31` | Real AHE and real weekly earnings, 1982-84 dollars | Nominal / CPI x 100; CPI-U for AE, CPI-W for PE |
| `56` / `81` | Aggregate weekly hours, thousands | EMP x AWH |
| `57` / `82` | Aggregate weekly payrolls, thousands of dollars | EMP x AWH x AHE |
| `58` / `83` | Aggregate weekly overtime hours, thousands | EMP x overtime hours |
| `16`, `17` / `34`, `35` | Indexes of aggregate hours and payrolls | 100 x aggregate / mean of the 12 months of the base year: 2007 for AE, 2002 for PE |
| `21`, `22`, `23`, `24` | Diffusion index over 1, 3, 6, 12 months | Mean over 4-digit industries of 100 (employment up), 50 (unchanged), 0 (down). Two series each: total private and manufacturing. The 12-month index is `U`, the others `S` |
| `25`; `19`, `20` / `36`, `37` | Quarterly averages of AE; of AWH and overtime | `S` only, stored at `M03`/`M06`/`M09`/`M12` only |
| `26` | AE 3-month average change, thousands | (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3 on the `S` series; can be negative |
| `C1`, `C2`, `C3`, `RR` | Survey collection rate at first, second, third closing; response rate, percent | One `U` series each; describe the survey, not the economy |
| `period` `M13` | Annual average | `U` series only, complete years only. Mean of 12 months for employment; employment-weighted for hours and hours-weighted for hourly earnings, not a simple mean |

### Coverage

- **Jobs, not people, and not all jobs.** Multiple jobholders are counted once per employer; the self-employed, farm and household workers are out. CES employment is not comparable with household-survey employment.
- **Industry detail differs by measure.** AE: 850 industries. Women: 608. AE hours and earnings: 549. PE: 426. Overtime: 71 (AE), 48 (PE), manufacturing only. Diffusion indexes, quarterly averages and the 3-month change exist for one to five top-level aggregates each.
- **History differs by measure.** AE hours and earnings do not exist before March 2006. PE hours and earnings go back to 1939 for a few aggregates and to 1990 for most industries.
- **Only currently published series are present.** A series that BLS stops publishing is removed with its history, so `end_year` is always the current year and the catalogue cannot tell you what used to exist.
- **There is no cell suppression.** A series has a row for every period in its span (two collection-rate series each lack one month in 1981-82). The only nulls are the 3,902 observations BLS could not produce after the 2025 lapse in appropriations.

### Quirks that are not apparent from the data

- **Every pull is a vintage.** Values are revised in place: the latest two months are preliminary (`footnote_codes` `P`), seasonally adjusted values shift every month, and each February the annual benchmark rewrites 21 months of `U` data and 5 years of `S` data. BLS keeps no earlier values in these files, and nothing in a row marks a revision. See [methodology_and_comparability.md](methodology_and_comparability.md#revisions).
- **The latest month covers only about 8% of series.** Detailed industries are first published a month late, and real earnings wait for the CPI release. In the current files 1,845 of 22,049 series reach October 2026. Use `ces.series.end_period` per series; an absent latest row means "not yet published". See [methodology_and_comparability.md](methodology_and_comparability.md#latest-month-coverage).
- **Footnote `I` on `ces.series`** ("seasonally adjusted independently", 8,272 `S` series) means the series is not a component of any seasonally adjusted aggregate, so `S` detail flagged `I` need not sum to its `S` parent. It is also, almost exactly, the set of `S` series published a month late. See [methodology_and_comparability.md](methodology_and_comparability.md#footnote-i-on-cesseries).
- **Seasonally adjusted aggregates are sums of adjusted components**, not direct adjustments of the unadjusted total.
- **History is rebuilt on the current NAICS.** All years in one pull use NAICS 2022 codes, including years before NAICS existed; older industry content is a reconstruction. Codes and content change at each NAICS revision (2008, 2012, 2018, 2023 releases), so an `industry_code` from an old pull may be gone or redefined.
- **Units vary by row.** Employment is in thousands, with no decimal for 21 top-level series and one decimal elsewhere (resolution 100 jobs); aggregates are in thousands of hours or dollars; indexes have different base years for AE (2007) and PE (2002).
- **Seasonally adjusted indexes** are scaled by the unadjusted base-year mean (observed), and seasonally adjusted real earnings use a different CPI series than unadjusted ones.
- **Negative values are legitimate** (`26`), and `value` null always coincides with footnote `A`. `footnote_codes` in the data table can be a comma-separated list (`E,F`).
- **The 2025 lapse in appropriations** left real earnings for October 2025 permanently missing, 2025 annual averages of real earnings computed over 11 months (footnote `B`), and special footnotes on the rate series. See [methodology_and_comparability.md](methodology_and_comparability.md#the-2025-lapse-in-appropriations).
- **BLS documentation contradicts the files in places.** The README shipped with the files ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)) misstates several layouts and never spells out the two-letter `publishing_status` values (`AO`, `AT`, `ET`; a base letter plus an overtime letter, confirmed from the data in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#publishing_status)); the [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) says the flat files hold only seasonally adjusted data, which is false. BLS pages also disagree on the sample's share of employment (about 26% in the FAQ and the [benchmark technical notes](https://www.bls.gov/web/empsit/cestn.htm), about one-third in [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)).

## Clean tables

`dd-clean bls build` turns the observations into four tables, one per question: `lake.data.bls.ces.monthly` (an
industry's jobs, hours and earnings by month, both adjustments, 1939 on), `ces.annual` (BLS's annual averages),
`ces.diffusion` (how broad-based job growth is) and `ces.collection_rates` (how complete the sample was). Each
holds one vintage and is replaced whole by every build. `where preliminary` is the latest release; only
`display_level = 2` within one adjustment adds up to total nonfarm: [clean_tables.md](clean_tables.md).

## Files in this directory

| File | Content |
|---|---|
| [ces_data_dictionary.md](ces_data_dictionary.md) | Raw tables `lake.raw.bls.ces.*`, field by field |
| [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md) | `series_id` anatomy; seasonal code; supersector tree and additivity; industry codes, `naics_code`, `display_level`, `publishing_status`; which data types exist where and since when; links, concept gaps and join rules against QCEW, SAE, OEWS, HMDA and external series |
| [methodology_and_comparability.md](methodology_and_comparability.md) | Concepts; units and precision; formulas for every derived measure with checks against the data; annual and quarterly averages; diffusion indexes; collection rates; estimation; seasonal adjustment and footnote `I`; reliability; monthly and benchmark revisions; latest-month coverage; missing values and the 2025 lapse; NAICS vintages and other breaks |
| [clean_tables.md](clean_tables.md), [ces_clean_data_dictionary.md](ces_clean_data_dictionary.md) | The four `lake.data.bls.ces` tables: how they are derived and queried safely, reference figures; field by field |

## Relationship to other datasets

Rules and caveats are in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#other-datasets).

| Dataset | Relationship | Join key |
|---|---|---|
| [QCEW](../qcew/README.md) | Sampling frame and annual benchmark source for CES employment. A census of UI-covered jobs, quarterly, 5 to 6 months later. CES national runs about 2% above QCEW because of scope | National totals by ownership; the clean tables' `naics_text` (plain codes) or `naics_code` (sectors) against QCEW `industry_code`, 2022 onward |
| [SAE (`sm`)](../sae/README.md) | Same survey and sample, estimated independently for states and metro areas. States do not sum to this dataset | `industry_code` at supersector level (not `43`, `44`), `data_type_code`, `seasonal`, `year`, `period` |
| [OEWS](../oews/README.md) | Separate annual survey of employment and wages by occupation; shares the QCEW frame and NAICS 2022. Different reference period and wage concept | The clean tables' `naics_code` against `oews.national_industry.naics_code` (private only: 611xxx and 622xxx against `oews.national_ownership`) |
| [HMDA](../../ffiec/hmda/README.md) | Unrelated. CES national has no geography or lender dimension | None |

## References

| Document | What it covers |
|---|---|
| [CES program home](https://www.bls.gov/ces/) | Overview, navigation to data, methods, notices, release dates |
| [Handbook of Methods: CES National](https://www.bls.gov/opub/hom/ces/) | Authoritative methodology; chapters on [concepts](https://www.bls.gov/opub/hom/ces/concepts.htm), [data sources](https://www.bls.gov/opub/hom/ces/data.htm), [design](https://www.bls.gov/opub/hom/ces/design.htm), [calculation](https://www.bls.gov/opub/hom/ces/calculation.htm), [presentation](https://www.bls.gov/opub/hom/ces/presentation.htm), [history](https://www.bls.gov/opub/hom/ces/history.htm) |
| [CES frequently asked questions](https://www.bls.gov/web/empsit/cesfaq.htm) | Revisions, benchmark, earnings caveats, collection versus response rate, comparison with other programs |
| [`ce.txt`](https://download.bls.gov/pub/time.series/ce/ce.txt) | README shipped with the flat files: survey summary, data types, `publishing_status` letters, file layouts (inaccurate in places) |
| [`ce.datatype`](https://download.bls.gov/pub/time.series/ce/ce.datatype), [`ce.footnote`](https://download.bls.gov/pub/time.series/ce/ce.footnote) | Authoritative code lists for measures and footnotes |
| [BLS series ID formats](https://www.bls.gov/help/hlpforma.htm) | Official position table for the `CE` series id |
| [CES Published Series](https://www.bls.gov/web/empsit/cesseriespub.htm) | Every CES industry with NAICS code, parent level, start year and published data types |
| [CES industry classification overview](https://www.bls.gov/ces/naics/) | Code structure; dates of the SIC-to-NAICS and NAICS conversions; [NAICS 2022 detail](https://www.bls.gov/ces/naics/naics-2022.htm) |
| [CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm) | X-13ARIMA-SEATS method and input files |
| [CES net birth-death model](https://www.bls.gov/web/empsit/cesbd.htm) | Model description, changes, monthly forecasts |
| [CES national benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm) | Latest benchmark, revision history, reconstructions, series changes; [technical notes](https://www.bls.gov/web/empsit/cestn.htm) |
| [Revisions between over-the-month estimates](https://www.bls.gov/web/empsit/cesnaicsrev.htm) | First, second and third estimates since 1979 |
| [CES vintage data](https://www.bls.gov/web/empsit/cesvininfo.htm) | As-first-published values since May 2003 (not in the lake) |
| [Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm) | Establishment versus household survey, sampling error |
| [Employment Situation](https://www.bls.gov/schedule/news_release/empsit.htm) and [Real Earnings](https://www.bls.gov/schedule/news_release/realer.htm) schedules | Release dates |
| [2025 lapse in appropriations: revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) | Cancelled and combined releases behind footnotes `A`, `B`, `D`, `E`, `F` |
| [CES notices](https://www.bls.gov/ces/notices/) | Dated corrections, series additions, methodology changes |
| [Data access tips](https://www.bls.gov/web/empsit/cestips.htm) | Industry code structure, SIC versus NAICS caveat |
