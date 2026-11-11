# SAE revisions, corrections and breaks over time

Why the same `series_id`, `year`, `period` can hold different values in different pulls of `lake.raw.bls.sae.data_1_alldata`, and where the long series are not comparable with themselves. How a new publication reaches the lake is in the [sourcing file](../../../sourcing/bls/SAE_state_and_metro_area_employment_hours_and_earnings.md). "Lake" refers to the vintage stamped 2026-10-20.

## Life cycle of an estimate

| Stage | When | What changes | Marker in the data |
|---|---|---|---|
| Preliminary | About 5 weeks after the reference week | First estimate of month t | `footnote_codes` = `P` |
| Final sample-based | One month later | Month t is revised once to include late sample reports; `P` is dropped | none |
| Concurrent seasonal re-estimation | Every month | `S` values for recent months can shift | none |
| Annual benchmark | With January data, normally March | `U`: about 21 months replaced or re-estimated. `S`: 5 years. Selected series further back | `benchmark_year` in `sae.series` increments |
| Later | Any time | Corrections, reconstructions for NAICS or area redefinitions, deletion of the series | `C` for corrections; nothing for the rest |

Sources: [SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm), [revisions overview](https://www.bls.gov/sae/tables/revisions/home.htm).

Facts that follow:

- In the lake, `P` is on exactly one row per series (22,927 rows), the latest month. Unlike the national CES, which revises the two previous months, SAE revises a month once before the benchmark.
- `U` values are effectively final about two years after first publication; `S` values after five.
- BLS keeps no database of first-published values: "LABSTAT" holds only current figures, and earlier vintages exist only in archived news releases ([Q&A](https://www.bls.gov/sae/questions-and-answers.htm), [release archive](https://www.bls.gov/bls/news-release/laus.htm)). The lake's raw tables are overwritten per fetch, so `dd_as_at_date` (the file's `Last-Modified`) is the only vintage label; `dd_effective_date` is the nominal first-release month of the row's period and does not move when a value is revised.
- BLS publishes revision tables separately: preliminary versus final by state ([monthly revisions](https://www.bls.gov/sae/tables/revisions/estimates-revisions.htm)) and as-previously-published versus as-revised for every series at the benchmark ([benchmark revisions](https://www.bls.gov/sae/tables/revisions/benchmark-revisions.htm)). Neither is in the lake.

## Annual benchmark

Sample-based employment levels drift from the truth because the estimator chains monthly changes. Once a year BLS replaces them with population counts: QCEW employment from unemployment-insurance tax records (about 97% of in-scope employment) plus noncovered employment from other sources such as the Railroad Retirement Board and County Business Patterns ([benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm), [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm)).

Anatomy of a benchmark, using the 2025 benchmark (published 2026-04-08 with January 2026 data, delayed from the usual March):

| Months (`U` series) | Treatment |
|---|---|
| April 2024 - September 2025 | Replaced by population counts |
| October - December 2025 | Re-estimated with the sample from the new September level |
| January 2026 onward | Sample-based, linked from the new level |

- Total `U` revision window: April 2024 to December 2025, 21 months. The HOM describes the standard as 20 months; the Q&A and the article say 21. `S` series were revised from January 2021.
- State and area benchmarks use QCEW through the third quarter, unlike the national CES, which benchmarks the March level only. A state series therefore consists of universe counts up to the September before the benchmark publication and of sample estimates after it.
- Size: mean absolute revision of statewide total nonfarm 0.9% (range -3.7% to 1.4%); metro areas 1.2% ([benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)).
- A preliminary estimate of the next benchmark is published in late August: for March 2026, on 2026-08-28, mean absolute state revision 0.4% ([preliminary benchmark release](https://www.bls.gov/news.release/presae.nr0.htm)). It is an announcement only and does not change the data. The final 2026 benchmark is scheduled for March 2027.
- `benchmark_year` is 2025 on every row of `sae.series`. It identifies the vintage and distinguishes no series from another.

Practical consequence: a break in the month-to-month change can appear at the seam between benchmarked and sample-based months (September/October and December/January of the benchmark year) in `U` series. The two-step seasonal adjustment exists to keep that seam out of `S` series ([seasonal adjustment](https://www.bls.gov/sae/seasonal-adjustment/)).

## Corrections

Errors found after publication are announced on the [SAE corrections page](https://www.bls.gov/bls/errata/sae_errata.htm) and in [notices](https://www.bls.gov/sae/notices/). A correction either replaces values or removes them.

| Date | Action | Trace in the lake |
|---|---|---|
| 2026-04-22 | Values published on 2026-04-08 corrected: All States diffusion indexes (3-, 6-, 12-month) for July 2024, and nine New Mexico employment series (total nonfarm, service-providing, government, local government in `S` and `U`; local government education in `U`) for June-August 2024, the 2024 annual averages of the `U` series, and the dependent type `26` values of total nonfarm (June-November 2024) | Exactly the 41 rows with `footnote_codes` = `C` |
| 2026-06-12 | Values removed as published in error: Washington-Arlington-Alexandria total private AE hours and earnings (`SMU114790005000000` + `02`/`03`/`11`), January 2007 - December 2010; Seattle-Tacoma-Bellevue state government educational services employment (`SMU53426609092161101`), January 1990 - December 1991 | Rows are gone and `begin_year` moved forward (2011 and 1992). No footnote |

So `C` marks replaced values only. A removal leaves no marker: the series simply starts later than it did in an earlier vintage. Whether a correction reaches the flat files on its announcement date or with the next monthly publication is unverified.

## Deleted series

`sae.series` lists live series only. When BLS discontinues a series it removes the series and all of its history from the database rather than setting an end date, which is why `end_year` and `end_period` are identical on every row.

With January 2026 data BLS discontinued about 900 detailed-industry series (AE and PE employment, hours and earnings) because of low or declining sample coverage; supersector-level all-employee series were kept ([notice](https://www.bls.gov/sae/notices/2026/notice-of-publication-changes-with-the-release-of-january-2026-data.htm), [list, XLSX](https://www.bls.gov/sae/notices/2026/bmrk-2025-discontinued-series.xlsx)). Those series cannot be obtained from the current files. The same publication added seasonally adjusted data for eight more areas.

The annual review of sample adequacy can drop or add series at every benchmark, so the set of `series_id`s is not stable between years.

## Missing values

- Within a series there are no missing months: for every series the number of monthly rows equals the number of months from (`begin_year`, `begin_period`) to (`end_year`, `end_period`) (lake).
- 65 rows have a null `value`: series `SMU53451040000000001` (Tacoma-Lakewood, WA metropolitan division, total nonfarm, `U`), 1982-1986 including the `M13` rows, with no footnote. The source token is `-`. BLS does not document the gap. It is the only place where a row exists without a value.
- There is no suppression code. A series that fails BLS's publication or confidentiality review is absent altogether ([HOM presentation](https://www.bls.gov/opub/hom/sae/presentation.htm)).

## Classification and geography vintages

The current files are internally consistent: all history is expressed in one industry classification and one set of area definitions. Each change of standard was handled by reconstructing history, so no break is flagged in the data, but reconstructed history is an approximation.

| Standard | In force in SAE since | Handling of history |
|---|---|---|
| NAICS 2022 | January 2023 data (published March 2023) | Affected series (notably retail trade and information) reconstructed; some discontinued ([NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm), [MLR article](https://www.bls.gov/opub/mlr/2024/article/reconstruction-of-ces-time-series-implementing-the-naics-2022-redefinitions.htm)) |
| Earlier NAICS revisions (2007, 2012, 2017) | 2008, 2012, 2018 | Reconstructed at each change ([HOM history](https://www.bls.gov/opub/hom/sae/history.htm)) |
| NAICS instead of SIC | January 2003 data | History reconstructed on a NAICS basis, most series back to 1990. SIC-based data are not comparable ([data access tips](https://www.bls.gov/sae/data/ces-state-and-area-data-access-tips.htm)); the SIC archives are listed in the sourcing file |
| OMB Bulletin 23-01 metro delineations (2020 Census) | January 2025 data (published March 2025) | All areas reconstructed back to about 1990 from QCEW county data. New England NECTAs and all nonstandard areas except New York City dropped ([notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm), [2024 benchmark article, PDF](https://www.bls.gov/sae/publications/benchmark-article/archives/annual-benchmark-article-2025.pdf)) |
| Earlier delineations | 2005 (all OMB MSAs first published), 2015 (2010 Census) | Reconstructed at each change ([HOM history](https://www.bls.gov/opub/hom/sae/history.htm)) |

Per the 2024 benchmark article, Bulletin 23-01 changed the composition of 80 MSAs, added 27, dropped 12 and recoded 3 without changing them. A `series_id` from a pull made before March 2025 can therefore refer to a different set of counties than the same `area_code` now, or not exist any more. This matters when comparing with data saved earlier or with sources that froze older delineations (see [relationships_to_other_datasets.md](relationships_to_other_datasets.md)).

For newly defined areas, hours and earnings history is shorter than employment history: total private hours and earnings begin in 2011 at the earliest for areas created by the 2025 redefinition (2024 benchmark article).

## Timeline of events that affect comparability

| When (data month) | Event | Effect | Source |
|---|---|---|---|
| 1939 | Start of statewide total nonfarm | 46 series | [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt) |
| 1990 | Start of most NAICS-based series | History before 1990 exists only for some totals | [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt) |
| Jan 2003 | SIC to NAICS | Older SIC series not comparable | [Data access tips](https://www.bls.gov/sae/data/ces-state-and-area-data-access-tips.htm) |
| 2007 | First AE hours and earnings in the files | Before this only PE hours and earnings exist | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| 2009 | Top-down controls to national estimates introduced | Method change | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| 2011 | BLS takes over production of state and area estimates from state agencies | Method change, more uniform estimation | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| Oct 2012 - Nov 2016 | Error in metro area and division hours and earnings; close to 1,000 series in about 350 areas suppressed on 2016-12-16, corrected series scheduled for the benchmark release of 2017-03-13 | Values for this span were republished | [2016 notice](https://www.bls.gov/sae/notices/2016/hours-and-earnings-error-suppression.htm) |
| Jan 2018 | Concurrent seasonal adjustment | `S` series revise monthly | [Seasonal adjustment](https://www.bls.gov/sae/seasonal-adjustment/) |
| Mar 2020 - Oct 2021 | COVID-19: extreme values, temporary changes to the birth-death model and outlier treatment | Outliers in every series | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| Jan 2022 | Third-generation small-area model | Modelled series change behaviour | [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm) |
| Jan 2023 | NAICS 2022 | Industry redefinitions | [NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm) |
| Jan 2025 | OMB Bulletin 23-01 delineations | Area redefinitions, NECTAs dropped | [Notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm) |
| Jan 2025 | Colorado: suspension of estimates announced 2024-12-18 because of state UI-system data problems, reversed 2025-02-20 | No gap in the lake: Colorado total nonfarm has every month of 2024-2026 | [Notice](https://www.bls.gov/sae/notices/2025/colorado-employment-and-unemployment-data.htm) |
| Oct 2025 | Lapse in federal appropriations: no October 2025 state or metro release; October data published with November data in January 2026 | October 2025 values are present in the lake; they were never published as preliminary on their own | [Revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) |
| Jan 2026 | Birth-death model change; about 900 series discontinued; 2025 benchmark (delayed to April 2026) | Catalogue shrinks | [Birth-death notice](https://www.bls.gov/sae/notices/2025/upcoming-changes-to-the-establishment-survey-birth-death-model.htm), [series notice](https://www.bls.gov/sae/notices/2026/notice-of-publication-changes-with-the-release-of-january-2026-data.htm) |

BLS notes that breaks caused by NAICS or area changes are flagged only in the month they occur and that reconstruction is not always possible ([Q&A](https://www.bls.gov/sae/questions-and-answers.htm)); the flat files carry no such flag at all.
