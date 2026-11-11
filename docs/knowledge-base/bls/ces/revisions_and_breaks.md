# CES national: revisions, missing data and breaks

Why the same (`series_id`, `year`, `period`) can hold a different `value` in two pulls, which observations are provisional or missing, and where the series are not comparable over time. Counts are from `ce.data.0.AllCESSeries` and `ce.series` as stamped 2026-11-06 13:30 GMT (first release of October 2026 data). The mechanics of fetching are in the [sourcing file](../../../sourcing/bls/CES_current_employment_statistics_national.md).

## Every pull is a vintage

BLS overwrites the whole database at each release and keeps no earlier values in LABSTAT ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). The lake tables are replaced whole, so `dd_as_at_date` (the file's `Last-Modified`, constant within a table) is the only vintage marker, and nothing in a row says whether or when it was revised: `dd_effective_date` is the nominal first-release month of the row's period (the month after the reference month) and a revision never moves it. Three overlapping revision cycles apply:

| Cycle | When | What changes | Marker in the data |
|---|---|---|---|
| Monthly sample revisions | Every Employment Situation release | The two months before the new month | `footnote_codes` `P` on the latest two months |
| Concurrent seasonal adjustment | Every release | `S` values of the same recent months (factors are re-estimated with each new month) | None |
| Annual benchmark | February release (January data) | `U`: 21 months. `S`: 5 years. More where a series is reconstructed | None |

Plus unscheduled corrections and reconstructions, announced on the [CES notices page](https://www.bls.gov/ces/notices/).

## Monthly cycle

Each month is published three times ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm), [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)):

| Release | Lag after the reference month | Status | Footnote |
|---|---|---|---|
| First preliminary | About 3 weeks | Based on the sample received so far | `P` |
| Second preliminary | + 1 month | More reports, corrected reports | `P` |
| Third ("final sample-based") | + 2 months | Held until the next benchmark | none |

"Final" means final until the benchmark, not final. BLS notes it can take nearly two years before a `U` estimate stops changing, and five for `S` ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)).

Observed: `P` is on 23,593 rows, all in 2026 `M09` (22,045) and `M10` (1,548). 2026 `M08`, which carried `P` in the previous upload, has none. The only rows in those months without `P` are on the collection-rate series `CEU00000000C1` (`M09`, `M10`) and `CEU00000000C2` (`M09`).

Size of the monthly revisions for the total nonfarm `S` over-the-month change, 1979 to present: mean absolute revision 56,000 from first to third estimate ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)).

### Latest-month coverage

The newest month does not exist for most series. In the 2026-11-06 files only 1,549 of 22,049 series have a 2026 `M10` row:

| `ces.series.end_period` (all `end_year` 2026) | Series | Which |
|---|---:|---|
| `M10` | 1,549 | 777 `S`, 772 `U` |
| `M09` | 20,498 | Everything else, including all real earnings and the 11 quarterly-average series |
| `M08` | 2 | `CEU00000000C3`, `CEU05000000RR` (third-closing rates exist only for months that have had their third release) |

Two separate rules produce this.

**1. Detailed industries are published one month late.** HOM calculation distinguishes series "published with first preliminary estimates" from "series published after the release of first preliminary estimates" ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm), seasonal adjustment section). The data show the cut by hierarchy depth, for `U` all-employee (`01`) series:

| `display_level` | Industries | With 2026 `M10` |
|---:|---:|---:|
| 0-4 | 119 | 119 |
| 5 | 249 | 54 |
| 6 | 316 | 2 |
| 7 | 166 | 0 |

So 175 of 850 industries have first-release employment. Fewer have the other measures: 38 industries have AE hours and earnings, 36 have PE measures, 22 have women employees, 3 have overtime measures. For every other series the first value published for a month is already the second preliminary estimate, and it carries `P` only once.

**2. Real earnings wait for the CPI.** Data types `12`, `13`, `31`, `32` are released with the Real Earnings news release on CPI day, usually the week after the Employment Situation ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm)). Between the two releases, no real earnings row exists for the newest month, at any level.

Practical rules:

- Take the latest period per series from `ces.series.end_year`/`end_period`, never from a global maximum over the data table.
- A cross-section "as of the latest month" silently drops about 80% of industries. For full industry detail use the previous month, which all monthly series share (still preliminary), or the month before that for a complete cross-section without `P`.
- An absent row for the latest month means "not yet published", not zero and not suppressed.

## Annual benchmark

Once a year the sample-based level for March is replaced by a near-universe count and the surrounding months are re-estimated ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [technical notes](https://www.bls.gov/web/empsit/cestn.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)):

- **Universe count.** About 97% comes from QCEW (unemployment insurance tax records); the remaining roughly 3%, jobs not covered by UI, is estimated from other sources such as County Business Patterns and the Railroad Retirement Board.
- **Timing.** Published with the first preliminary January estimates in the February release. The March 2025 benchmark was published on 2026-02-11.
- **Wedge.** The March difference is spread linearly back over the 11 preceding months (the previous April gets 1/12 of it, February 11/12).
- **Forward months.** April onward is recomputed from the new March level using the sample links and re-run birth-death forecasts.
- **Window.** `U` data are revised for 21 months (April of the benchmark year minus one through December; for the March 2025 benchmark, April 2024 to December 2025). `S` data are revised for 5 years (January 2021 to December 2025), longer for reconstructed series.
- **Scope.** Only employment is benchmarked. PE and WE follow through their ratios to AE. Hours and earnings are not benchmarked but change where the employment weights used in aggregation change.
- **Preliminary announcement.** BLS announces a preliminary benchmark figure in late summer ([preliminary benchmark release](https://www.bls.gov/news.release/prebmk.htm)). It does not change the published series; the files change only in February.

Benchmark revisions to March total nonfarm, not seasonally adjusted ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)):

| March | Revision (thousands) | Percent |
|---|---:|---:|
| 2015 | -172 | -0.1 |
| 2016 | -81 | -0.1 |
| 2017 | +135 | +0.1 |
| 2018 | -16 | less than 0.05 |
| 2019 | -489 | -0.3 |
| 2020 | -121 | -0.1 |
| 2021 | -7 | less than 0.05 |
| 2022 | +506 | +0.3 |
| 2023 | -187 | -0.1 |
| 2024 | -598 | -0.4 |
| 2025 | -862 (-861 excluding a series reconstruction; -898 seasonally adjusted) | -0.5 |

The preliminary estimate for March 2026, announced 2026-08-28, is -79,000 (-0.1%); the final figure enters the files with the release of 2027-02-05 ([Employment Situation schedule](https://www.bls.gov/schedule/news_release/empsit.htm)).

Consequence for analysis: a level comparison across a benchmark month within one vintage is clean (the wedge removes the step), but growth rates for the 21 months before the latest benchmark-covered December differ between vintages, and the months after the last benchmarked March rest on sample plus birth-death forecasts only.

## Recovering earlier vintages

The flat files cannot do it. BLS publishes a separate vintage product ([description](https://www.bls.gov/web/empsit/cesvininfo.htm), [downloads](https://www.bls.gov/web/empsit/cesvindata.htm)): for AE at 3-digit NAICS and above, every published value of every reference month since the release of May 2003 data, updated once a year through the month before the most recent benchmark. It is not in the lake. The first, second and third estimates of the total nonfarm change since 1979 are tabulated as HTML ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)).

## Missing values and footnotes

CES national has no disclosure suppression: a series either exists with a value in every period of its span or is not published at all. An industry that fails the publication standards (small sample, low response, dominance by a few reporters) is removed as a whole series at the annual review ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm), [HOM data sources](https://www.bls.gov/opub/hom/ces/data.htm)). Removed series are deleted with their history; `ces.series` lists only live series, which is why `end_year` is always the current year.

Checked on the 2026-11-06 files: between `ces.series.begin_year`/`begin_period` and `end_year`/`end_period` every monthly series has a row for every month and every quarterly-average series a row for every quarter end, and the catalogue's begin and end equal the first and last data row on all 22,049 series. The two exceptions are absent rows (not nulls) on collection-rate series: `CEU00000000C2` has no 1982 `M05` and `CEU00000000C3` no 1981 `M02`. Annual averages (`M13`) exist for exactly the series-years that have 12 monthly rows, so those two years, each series' first partial year and the current year have none.

The only null `value` rows and all footnotes other than `P` come from one event.

### The 2025 lapse in appropriations

Federal appropriations lapsed from 2025-10-01 to 2025-11-12. BLS did not publish an October 2025 Employment Situation; October 2025 CES estimates were published together with November data on 2025-12-16, and October 2025 real earnings were never produced because the October CPI could not be collected ([revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm), [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)). Footprint in the data ([ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote) for the texts):

| Footnote | Rows | Where | `value` |
|---|---:|---|---|
| `A` data unavailable | 3,902 | 2025 `M10` on every real earnings series (`12`, `13`, `31`, `32`; `S` and `U`; 3,900 rows), `CEU00000000C1` 2025 `M10`, `CEU00000000C2` 2025 `M09` | null |
| `B` annual average omits October | 1,950 | 2025 `M13` on every `U` real earnings series | present (an 11-month average) |
| `D` annual average omits one observation | 2 | 2025 `M13` on `CEU00000000C1` and `C2` | present |
| `E` impacted by the lapse | 7 | 2025 `M09`-`M11` on the four rate series | present |
| `E,F` impacted; initial release of October 2025 data | 1 | `CEU00000000C2` 2025 `M10` | present |

- Null `value` and footnote `A` coincide exactly (3,902 rows each).
- Nominal employment, hours and earnings for October 2025 exist and carry no footnote; only the first-release vintage of October 2025 was skipped.
- A 2025 annual average of real earnings is not comparable with other years' at full precision.
- `footnote_codes` can hold a comma-separated list (`E,F`), so test membership, not equality.
- The codes were added for this event; `C` and other letters are unused. [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt) documents only `I` and a lowercase `p`.

## Classification vintages

CES history is rebuilt on the current industry classification at each NAICS revision, so one vintage of the files is internally consistent, but `industry_code` values and their content change between vintages ([CES industry classification overview](https://www.bls.gov/ces/naics/)):

| Change | First reference month | Release |
|---|---|---|
| SIC to NAICS 2002 | May 2003 | 2003-06-06 |
| NAICS 2007 | January 2008 | 2008-02-01 |
| NAICS 2012 | January 2012 | 2012-02-03 |
| NAICS 2017 | January 2018 | 2018-02-02 |
| NAICS 2022 | January 2023 | 2023-02-03 |

- **SIC era.** SIC-based series stop with April 2003 data and live in a separate frozen database (`ee`), which is not in the lake. BLS states SIC and NAICS series are not comparable ([data access tips](https://www.bls.gov/web/empsit/cestips.htm)). Everything in `ce` before 2003 is a NAICS-basis reconstruction, which is why most detailed series start in 1990 and only aggregates reach 1939.
- **NAICS 2022.** About 10% of CES employment was reclassified, mostly in retail trade and information. Examples: `50511000` became `50513000`; nonstore retailers `42454000` was discontinued; `55523110` and `55523120` merged into `55523150`. History was reconstructed by applying March 2022 ratios of employment moving between old and new industries, held constant back in time, usually to 1990 ([NAICS 2022 in CES](https://www.bls.gov/ces/naics/naics-2022.htm), [Monthly Labor Review, 2024](https://www.bls.gov/opub/mlr/2024/article/reconstruction-of-ces-time-series-implementing-the-naics-2022-redefinitions.htm)).
- A reconstructed history is an approximation: the pre-2022 path of a redefined industry reflects fixed 2022 shares, not what was measured at the time.
- An `industry_code` saved from an older pull may be absent, or mean something else, in the current files. Do not join `ces.industry` from one vintage to data from another.
- A NAICS 2027 revision has been proposed by OMB ([Federal Register, 2026-07-13](https://www.govinfo.gov/content/pkg/FR-2026-07-13/pdf/2026-14086.pdf)). BLS adoption timing for CES is unverified.

## Other breaks and caveats

| When | What | Effect | Source |
|---|---|---|---|
| 2000-2003 | Sample redesigned from quota to probability sample, phased in by industry | Revision statistics for 2003 are not available; estimates before and after rest on different designs | [HOM history](https://www.bls.gov/opub/hom/ces/history.htm) |
| 2006 `M03` | First observation of every AE hours and earnings series (collection began in 2006; BLS first released the series as experimental) | No AE hours or earnings before this month; use PE series for long histories | [HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm), [HOM history](https://www.bls.gov/opub/hom/ces/history.htm) |
| 2007 | Tips added to the payroll definition for most private service-providing industries | Possible level effect in earnings (unverified in the data) | [HOM history](https://www.bls.gov/opub/hom/ces/history.htm) |
| 2002 / 2007 | Index base years (PE / AE) | AE and PE indexes are on different bases and cannot be compared in level | [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) |
| 2020-03 to 2021-10 | COVID-19: extreme monthly changes; temporary changes to the birth-death model and outlier treatment | Outliers in every series; seasonal factors around this period were handled specially | [CES notices](https://www.bls.gov/ces/notices/), [birth-death page](https://www.bls.gov/web/empsit/cesbd.htm) |
| 2024-12-06 | Rate series `C1`, `C2`, `C3`, `RR` added, with history from 1981 and 2009 | `data_type_code` is no longer all numeric | [Notice](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm) |
| 2025-02-07 | Response rates for February 2020, March 2020, August 2021 and the 2020 and 2021 annual averages corrected in the database | Example of a silent in-place correction | [Notice](https://www.bls.gov/ces/notices/2025/response-rate-corrections-in-bls-database.htm) |
| 2025-10 | Lapse in appropriations | Section above | [Revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) |
| 2026-01 | Birth-death model begins to use current sample information each month | Affects estimates after the March 2025 benchmark | [Birth-death page](https://www.bls.gov/web/empsit/cesbd.htm) |
| Every February | Annual sample review can add or drop published series; reconstructions of individual industries are folded into the benchmark | The series set differs between vintages. The 2025 benchmark moved central-bank employment between two `55` industries | [Benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [publication changes](https://www.bls.gov/web/empsit/cesnewseries.htm) |

## Release calendar

- Employment Situation: 8:30 ET, usually the third Friday after the week containing the 12th of the reference month ([schedule](https://www.bls.gov/schedule/news_release/empsit.htm)).
- Real Earnings: 8:30 ET on CPI day ([schedule](https://www.bls.gov/schedule/news_release/realer.htm)).
- Both restamp the files. Specific upcoming dates are in the sourcing file.

## References

| Document | What it covers |
|---|---|
| [HOM: presentation](https://www.bls.gov/opub/hom/ces/presentation.htm) | Monthly and benchmark revision policy, corrections |
| [HOM: calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Benchmark method and wedge; which series are published after the first preliminary release |
| [CES national benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm) | Latest benchmark, revision history table, reconstructions, series changes |
| [Technical notes for the benchmark](https://www.bls.gov/web/empsit/cestn.htm) | Universe sources, revision windows |
| [Revisions between over-the-month estimates](https://www.bls.gov/web/empsit/cesnaicsrev.htm) | First, second and third estimates since 1979 |
| [CES vintage data](https://www.bls.gov/web/empsit/cesvininfo.htm) | As-first-published values since May 2003 |
| [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) | Time to finality, reasons for revision, series removal |
| [2025 lapse: revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) | Cancelled and combined releases for October 2025 |
| [ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote) | Exact footnote texts |
| [CES industry classification overview](https://www.bls.gov/ces/naics/) | Dates of each NAICS conversion |
| [NAICS 2022 in CES](https://www.bls.gov/ces/naics/naics-2022.htm) | Reclassified, new and discontinued series; reconstruction ratios |
| [CES notices](https://www.bls.gov/ces/notices/) | Dated corrections, series additions, model changes |
