# CES: Current Employment Statistics, National (BLS `ce`)

The national half of the monthly BLS payroll (establishment) survey behind the "nonfarm payrolls" figure of the Employment Situation release ([program home](https://www.bls.gov/ces/), [Handbook of Methods](https://www.bls.gov/opub/hom/ces/)).

Table names in this directory are written without the catalog: `raw.bls.ces.series` is `duckdata.raw.bls.ces.series`, `data.bls.ces.monthly` is `duckdata.data.bls.ces.monthly`. A `ce.` name (`ce.series`) is BLS's file. Counts are from the upload stamped 2026-11-10 13:30 UTC (the Real Earnings release for October 2026) unless stated otherwise. How the files are fetched is in the [sourcing file](../../../sourcing/bls/CES_current_employment_statistics_national.md).

## What the dataset is

| Aspect | Value |
|---|---|
| Unit of observation | One estimate per series per period. A series is one (seasonal adjustment, industry, measure) combination |
| Measures | Jobs (all employees, women, production and nonsupervisory employees); average weekly hours, overtime hours, hourly and weekly earnings; and values BLS derives from them (real earnings, aggregate hours and payrolls and their indexes, diffusion indexes, quarterly averages); 4 survey collection and response rate series. 41 `data_type_code` values: [availability](identifiers_and_crosswalks.md#data-types-by-availability), [formulas](methodology_and_comparability.md#derived-measures) |
| Universe | Nonfarm payroll jobs, not people: a person on two payrolls counts twice; the self-employed, farm, private-household and military jobs are out. Hours and earnings cover the private sector only. Average hourly earnings are not a wage rate: [concepts](methodology_and_comparability.md#concepts) |
| Source | Sample survey of about 119,000 businesses and government agencies, about 622,000 worksites ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)), benchmarked every year to a near-census count based on QCEW |
| Reference period | The pay period that includes the 12th of the month |
| Geography | United States only (50 states and DC). Sub-national detail is [SAE](../sae/README.md) |
| Industry | 850 CES industry codes built on NAICS 2022, in an overlapping hierarchy. Government is defined by ownership. No occupation dimension |
| Time span | Monthly; 1939 to present for 108 series (aggregates), 1990 for most employment and production-employee series, March 2006 for all-employee hours and earnings. Annual averages on unadjusted series |
| Size | 22,049 series (11,027 seasonally adjusted, 11,022 not); 8,404,025 observations (2026-11-10 upload) |
| Frequency | Two uploads a month (Employment Situation, then Real Earnings); every upload replaces the full history |

## Tables

`just build bls ces` turns the observations into four clean tables, one per question. Each holds one vintage and is replaced whole by every build. Derivation and safe querying: [clean_tables.md](clean_tables.md); fields: [ces_clean_data_dictionary.md](ces_clean_data_dictionary.md).

| Table | Question |
|---|---|
| `data.bls.ces.monthly` | An industry's jobs, hours and earnings by month, both adjustments, 1939 on |
| `data.bls.ces.annual` | BLS's annual averages |
| `data.bls.ces.diffusion` | How broad-based job growth is |
| `data.bls.ces.collection_rates` | How complete the sample behind a month's estimate was |

The raw tables `raw.bls.ces.*` are BLS's files as landed (observations, the series catalogue and six code lists): [ces_data_dictionary.md](ces_data_dictionary.md).

## Quirks that are not apparent from the data

- **Industries overlap.** Only `display_level = 2` (the 11 supersector totals) within one adjustment sums to total nonfarm; `display_level` is print indentation, not a tree. See [what adds up](clean_tables.md#what-adds-up) and [the hierarchy](identifiers_and_crosswalks.md#supersectors-and-the-aggregation-hierarchy).
- **Adjusted and unadjusted are two estimates of the same thing.** Filter one; never add them. See [seasonal code](identifiers_and_crosswalks.md#seasonal-code).
- **Every upload is a vintage.** Values are revised in place every month and every February, and no row marks a revision. See [revisions](methodology_and_comparability.md#revisions).
- **The latest month covers about 8% of series** (1,845 of 22,049 in the 2026-11-10 upload): detailed industries are published a month late and real earnings wait for the CPI. An absent row means "not yet published". See [latest-month coverage](methodology_and_comparability.md#latest-month-coverage).
- **Measures differ in industry detail and history.** All-employee jobs exist for all 850 industries, hours and earnings for 549, production-employee measures for 426, overtime for manufacturing only, government has employment only. See [availability](identifiers_and_crosswalks.md#data-types-by-availability) and [`publishing_status`](identifiers_and_crosswalks.md#publishing_status).
- **No cell suppression, and only currently published series are present.** A dropped series disappears with its history. The only nulls are the 3,902 observations BLS never produced after the 2025 lapse in appropriations. See [missing values](methodology_and_comparability.md#missing-values-and-footnotes).
- **Annual averages of hours and earnings are weighted**, not means of the 12 months. See [annual averages](methodology_and_comparability.md#annual-averages-m13).
- **History is rebuilt on the current NAICS** (2022), including years before NAICS existed; an `industry_code` from an old upload may be gone or redefined. See [classification vintages](methodology_and_comparability.md#classification-vintages).
- **Seasonally adjusted aggregates are sums of adjusted components**, and adjusted detail flagged `I` does not sum to its adjusted parent. See [footnote `I`](methodology_and_comparability.md#footnote-i).
- **Units vary by measure**, and negative values are legitimate (data type `26`). See [units](methodology_and_comparability.md#units-and-precision).

## Files in this directory

| File | Content |
|---|---|
| [clean_tables.md](clean_tables.md) | The four `data.bls.ces` tables: derivation rules, how to query them, joins, reference figures |
| [ces_clean_data_dictionary.md](ces_clean_data_dictionary.md) | Clean tables, field by field |
| [ces_data_dictionary.md](ces_data_dictionary.md) | Raw tables `raw.bls.ces.*`, field by field |
| [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md) | `series_id`, seasonal code, supersector tree, industry codes, `display_level`, `publishing_status`, which data types exist where; concept gaps against QCEW, SAE and OEWS |
| [methodology_and_comparability.md](methodology_and_comparability.md) | Concepts, units, formulas of derived measures, annual averages, seasonal adjustment, revisions and the benchmark, latest-month coverage, missing values and the 2025 lapse, breaks |

## Relationship to other datasets

Concept gaps are in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#other-datasets); join keys and runnable queries in [clean_tables.md](clean_tables.md#joins).

| Dataset | Relationship | Join key |
|---|---|---|
| [QCEW](../qcew/README.md) | Sampling frame and annual benchmark source for CES employment. A census of UI-covered jobs, quarterly, 5 to 6 months later. CES national runs about 2% above QCEW because of scope | National totals by ownership; the clean tables' `naics_text` (plain codes) or `naics_code` (sectors) against QCEW `industry_code`, 2022 onward |
| [SAE (`sm`)](../sae/README.md) | Same survey and sample, estimated independently for states and metro areas. States do not sum to this dataset | `industry_code` at supersector level (not `43`, `44`), adjustment, month |
| [OEWS](../oews/README.md) | Separate annual survey of employment and wages by occupation; shares the QCEW frame and NAICS 2022. Different reference period and wage concept | The clean tables' `naics_code` against OEWS `naics_code` (private only) |
| [HMDA](../../ffiec/hmda/README.md) | Unrelated. CES national has no geography or lender dimension | None |

## References

| Document | What it covers |
|---|---|
| [CES program home](https://www.bls.gov/ces/) | Overview, navigation to data, methods, notices, release dates |
| [Handbook of Methods: CES National](https://www.bls.gov/opub/hom/ces/) | Authoritative methodology; chapters on [concepts](https://www.bls.gov/opub/hom/ces/concepts.htm), [data sources](https://www.bls.gov/opub/hom/ces/data.htm), [design](https://www.bls.gov/opub/hom/ces/design.htm), [calculation](https://www.bls.gov/opub/hom/ces/calculation.htm), [presentation](https://www.bls.gov/opub/hom/ces/presentation.htm), [history](https://www.bls.gov/opub/hom/ces/history.htm) |
| [CES frequently asked questions](https://www.bls.gov/web/empsit/cesfaq.htm) | Revisions, benchmark, earnings caveats, collection versus response rate, comparison with other programs |
| [`ce.txt`](https://download.bls.gov/pub/time.series/ce/ce.txt) | README shipped with the flat files: survey summary, data types, `publishing_status` letters, file layouts (inaccurate in places: [sourcing quirks](../../../sourcing/bls/CES_current_employment_statistics_national.md#quirks)) |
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
