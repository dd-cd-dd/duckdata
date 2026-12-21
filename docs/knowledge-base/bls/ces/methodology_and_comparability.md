# CES national: methodology and comparability

What each measure means, how BLS produces and revises it, and where the series are not comparable over time. The
primary source is the [BLS Handbook of Methods, CES National](https://www.bls.gov/opub/hom/ces/) (HOM). "Checked"
means recomputed from `raw.bls.ces.data_0_allcesseries` over every series and month where all inputs exist. Naming
and the reference vintage are in the [README](README.md).

## Concepts

From [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) and the [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm):

| Concept | Definition | Consequence |
|---|---|---|
| Employment | Number of jobs: persons on establishment payrolls who received pay for any part of the pay period that includes the 12th of the month | A person on two payrolls is counted twice. Paid leave counts; unpaid leave, layoff or a strike lasting the whole pay period does not |
| Scope ("nonfarm payroll") | Excludes sole proprietors, the unincorporated self-employed, unpaid family and volunteer workers, farm workers, private-household workers, the military and staff of some intelligence agencies | Narrower than household-survey employment; not comparable with it |
| All employees (AE) | Everyone on the payroll, including salaried corporate officers | - |
| Women employees (WE) | Women on the payroll | Published for fewer industries than AE |
| Production and nonsupervisory employees (PE) | Production and related employees in manufacturing and in mining and logging; construction employees in construction; nonsupervisory employees in private service-providing industries | The definition depends on the industry. About 82% of private AE (2026-09 adjusted: 110.8 of 135.8 million) |
| Hours | Hours for which pay was received in the pay period, including overtime, paid leave and standby time | Hours paid, not hours worked or scheduled |
| Overtime hours | Hours paid at a premium rate; collected for manufacturing only | Overtime measures exist only under supersectors `30`, `31`, `32` |
| Payroll | Gross pay before deductions, including overtime pay, paid leave and commissions paid at least monthly | Excludes irregular bonuses, retroactive pay, payments in kind, employer-paid benefits and employer payroll taxes |
| Hours and earnings scope | Private sector only | No government (`90`), total nonfarm (`00`) or service-providing (`07`) hours or earnings series |

Average hourly earnings are not wage rates: they move with the mix of industries, occupations, overtime and part-time work, and BLS points to the Employment Cost Index for pure labor-cost change ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). Total private adjusted AHE rose 4.6% from March to April 2020 (28.73 to 30.04) while employment fell 15.3%.

## Units and precision

Units of the raw `value` by data type. The clean tables convert every "thousands" type to whole units ([clean_tables.md](clean_tables.md#decisions)).

| Data types | Unit | Decimals |
|---|---|---|
| `01`, `06`, `10` | Thousands of jobs | 0 for the 16 industries at `display_level` 0 to 2, `31000000`, `32000000` and the federal, state and local government totals (exhibit 1 of [HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm); the three government totals are observed, not in the exhibit); 1 elsewhere, a resolution of 100 jobs |
| `02`, `04`, `07`, `09`, `19`, `20`, `36`, `37` | Hours per week | 1 |
| `03`, `08`, `11`, `15`, `30`, `33` | Current dollars (per hour or per week) | 2 |
| `12`, `13`, `31`, `32` | Constant 1982-84 dollars | 2 |
| `16`, `17`, `34`, `35` | Index, base-year average = 100 | 1 |
| `21`-`24` | Diffusion index, 0 to 100 | 1 |
| `25`, `26` | Thousands of jobs | 0 |
| `56`, `58`, `81`, `83` | Thousands of hours per week | 0 |
| `57`, `82` | Thousands of dollars per week | 0 |
| `C1`, `C2`, `C3`, `RR` | Percent | 1 |

## Derived measures

Only employment (AE, PE, WE), average weekly hours (AWH), average weekly overtime hours and average hourly earnings (AHE) are estimated from the sample. Everything else is arithmetic on those ("Derivative data" in [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)), computed by BLS from unrounded estimates, so recomputing from published values matches only to rounding. `EMP` is `01` for AE measures and `06` for PE measures.

| Data type (AE / PE) | Formula | Checked |
|---|---|---|
| `11` / `30` Average weekly earnings (AWE) | AWH x AHE (`02` x `03`; `07` x `08`) | Equals the product of the published inputs to within half a cent on all 672,070 rows (2026-11-10 upload) |
| `56` / `81` Aggregate weekly hours | EMP x AWH | Within 0.5% |
| `57` / `82` Aggregate weekly payrolls | EMP x AWH x AHE | Within 0.1% |
| `58` / `83` Aggregate weekly overtime hours | EMP x average weekly overtime hours | Within 2% (overtime hours have one decimal) |
| `15` / `33` AHE excluding overtime | AHE x AWH / (AWH + overtime / 2): assumes overtime is paid at time and a half. Manufacturing only | Within 1 cent on all 82,222 rows |
| `16` / `34` Index of aggregate weekly hours | 100 x aggregate hours / mean of the 12 monthly aggregates of the base year | See index base below |
| `17` / `35` Index of aggregate weekly payrolls | 100 x aggregate payrolls / mean of the 12 monthly aggregates of the base year | See index base below |
| `13` / `32` Real AHE; `12` / `31` real AWE | Nominal / CPI x 100 | Implied CPI is the same across industries in a month |
| `25` AE quarterly average | Mean of the 3 monthly adjusted values of the quarter | Within rounding on all rows |
| `19`, `36` AWH quarterly average | Sum of 3 months of aggregate hours / sum of 3 months of employment | Exact to one decimal on all 164 (`19`) and 602 (`36`) rows |
| `20`, `37` Overtime quarterly average | Sum of 3 months of aggregate overtime hours / sum of 3 months of employment | Exact to one decimal on all 82 (`20`) and 283 (`37`) rows |
| `26` AE 3-month average change | (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3 on the adjusted series, rounded to a whole thousand | Within rounding on all 2,102 rows. Negative on 402 |
| `21`-`24` Diffusion index | See [Diffusion indexes](#diffusion-indexes) | - |

- **Index base.** 2007 for AE and 2002 for PE, so the two are not comparable in level. The adjusted index is the adjusted aggregate over the base-year mean of the **unadjusted** aggregate (observed; HOM does not say): for `16` the unadjusted base reproduces the published adjusted value to the tenth on 129,068 of 135,641 rows, the adjusted base on 29,802. An adjusted index therefore does not average exactly 100 over its base year.
- **Real earnings deflators.** CPI-U for AE and CPI-W for PE, both 1982-84 = 100 ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)), so AE and PE real earnings are not comparable in level. Adjusted series use a seasonally adjusted CPI: the implied AE deflator for August 2026 is 334.1 adjusted against 335.0 unadjusted. The CPI itself is not in this dataset.
- **Quarterly averages** (`19`, `20`, `25`, `36`, `37`) are adjusted only and have rows only at `M03`, `M06`, `M09`, `M12`: the quarter-end row is the quarter's average, not a monthly value.

### Annual averages (`M13`)

`M13` rows exist only on unadjusted series, for complete calendar years, and not for data type `24`. They are not all simple means ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm), equation 13):

| Measure | Annual average | Checked |
|---|---|---|
| Employment (`01`, `06`, `10`) | Sum of 12 months / 12 | Within rounding |
| AWH, overtime hours | Sum of 12 months of aggregate hours / sum of 12 months of employment (employment-weighted) | Within rounding; a simple mean of the monthly AWH is off by up to 2.7 hours |
| AHE | Sum of 12 months of aggregate payrolls / sum of 12 months of aggregate hours (hours-weighted) | Within half a cent; a simple mean is off by up to $2.50 |
| AWE | Annual AWH x annual AHE | Within rounding of the inputs; a simple mean of the monthly AWE is off by up to $118.87 |
| Real earnings | Annual AWE or AHE / annual average CPI x 100 | Not checked |

The 2025 averages of real earnings and of two collection rates omit a month: [the 2025 lapse](#the-2025-lapse-in-appropriations).

### Diffusion indexes

From [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) and [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm):

- For each component industry, compare AE employment with its level 1, 3, 6 or 12 months earlier. Score 100 for an increase, 50 for no change, 0 for a decrease. The index is the mean score.
- Components are the 4-digit NAICS AE series (the 3-digit series where that is the lowest published level). Two indexes per span: total private (`05000000`) and manufacturing (`30000000`).
- The 1-, 3- and 6-month spans (`21`, `22`, `23`) use adjusted data and are adjusted series; the 12-month span (`24`) uses unadjusted data and is an unadjusted series.
- 50 means as many industries grew as shrank. The index says nothing about the size of the changes, and it is not an employment level: never aggregate it by `industry_code`.

### Collection and response rates

Four unadjusted series describe the survey, not the economy ([notice of 2024-12-06](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm), definitions in the [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)):

| Series | Meaning |
|---|---|
| `CEU00000000C1`, `C2`, `C3` | Collection rate for total nonfarm at the first, second and third (final) closing for the reference month: responding reporting locations / locations selected, after removing out-of-business units, prior refusals and units delinquent for more than 6 months |
| `CEU05000000RR` | Response rate for total private at the third closing: responding UI accounts / UI accounts selected, with refusals and long-term delinquents kept in the denominator |

The row for month *t* is the rate when month *t* was first published (`C1`), revised a month later (`C2`) and two months later (`C3`, `RR`), so the series end one month apart. BLS corrected some historical response rates in place on 2025-02-07 ([notice](https://www.bls.gov/ces/notices/2025/response-rate-corrections-in-bls-database.htm)).

## Estimation, seasonal adjustment and reliability

- **Estimation.** A probability sample drawn from QCEW records; all-employee jobs are moved month to month by a weighted link relative plus a net birth-death forecast, and the March level is replaced once a year by a near-census count ([HOM design](https://www.bls.gov/opub/hom/ces/design.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm), [birth-death model](https://www.bls.gov/web/empsit/cesbd.htm)). Basic cells sum upward to total private and total nonfarm.
- **Sample share.** BLS pages disagree: "about 26 percent" of universe employment ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)), "approximately one-third of all nonfarm payroll jobs" ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)); both fetched 2026-11-09.
- **Seasonal adjustment.** X-13ARIMA-SEATS, run concurrently: factors are re-estimated every month, so adjusted values of recent months shift at every release ([CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm)). Detailed series are adjusted directly and higher levels are the sum of adjusted components, so adjusting an unadjusted aggregate yourself will not reproduce the published adjusted value.
- **Sampling error.** The 90% confidence interval on the monthly change in total nonfarm employment is about plus or minus 122,000 ([Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm), October 2026 edition). Standard errors by industry are not in the flat files.
- **Revision size.** The mean absolute revision from first to third estimate of the monthly adjusted change in total nonfarm is 56,000, 1979 to present ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)); the annual benchmark revision has averaged 0.2% in absolute terms over the last ten years ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)).

### Footnote `I`

`raw.bls.ces.series.footnote_codes` = `I` ("Seasonally Adjusted Independently") is on 8,272 of the 11,027 adjusted series (2026-11-10 upload) and on no unadjusted series. HOM defines them as the series published after the first preliminary estimates, which "are seasonally adjusted directly but are not used in aggregation" ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)); in the data the overlap with series published a month late is close but not exact (18 `I` series reach the newest month). An adjusted series flagged `I` is not a building block of any adjusted aggregate, so `I` series need not sum to their published adjusted parent. The flag varies by measure within an industry and is not carried into the clean tables.

## Revisions

BLS overwrites the whole database at each release and keeps no earlier values in it ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). A lake table keeps each upload fetched beside the others ([current upload](../../../sourcing/bls/README.md#which-upload-is-current)), so `dd_as_at_date` is the only vintage marker and nothing in a row says whether or when it was revised ([lineage columns](../../../dev/ARCHITECTURE.md#lineage)). Three overlapping cycles apply, plus unscheduled corrections announced on the [CES notices page](https://www.bls.gov/ces/notices/):

| Cycle | When | What changes | Marker in the data |
|---|---|---|---|
| Monthly sample revisions | Every Employment Situation release | The two months before the new month: each month is published as a first preliminary (about 3 weeks after it), a second preliminary (+1 month) and a third, "final sample-based" estimate (+2 months) ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm)) | Footnote `P` on the latest two months (23,889 raw rows: 22,045 in 2026 `M09`, 1,844 in `M10`); `preliminary` in the clean tables |
| Concurrent seasonal adjustment | Every release | Adjusted values of the same recent months | None |
| Annual benchmark | February release (January data) | Unadjusted: 21 months. Adjusted: 5 years. More where a series is reconstructed | None |

"Final" means final until the benchmark: BLS notes it can take nearly two years before an unadjusted estimate stops changing, and five for adjusted ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)).

The lake holds no earlier CES upload, so first prints cannot be reproduced from it. BLS's separate vintage product and revision tables are listed under [Not collected](../../../sourcing/bls/CES_current_employment_statistics_national.md#not-collected) in the sourcing file.

### Latest-month coverage

The newest month does not exist for most series:

| `raw.bls.ces.series.end_period` (all `end_year` 2026; 2026-11-10 upload) | Series | Which |
|---|---:|---|
| `M10` | 1,845 | 925 adjusted, 920 unadjusted |
| `M09` | 20,202 | Everything else, including the 11 quarterly-average series |
| `M08` | 2 | `CEU00000000C3`, `CEU05000000RR` (third-closing rates) |

Two rules produce this. Detailed industries are published one month late: [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) distinguishes series "published with first preliminary estimates" from those published after, and in the data 175 of 850 industries have first-release employment (all 119 at `display_level` 0-4, 54 of 249 at level 5, 2 of 316 at level 6, none at level 7), fewer for other measures (38 with AE hours and earnings, 36 with PE measures, 22 with women employees). And real earnings (`12`, `13`, `31`, `32`) are released on CPI day, usually the week after the Employment Situation ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm)); until then no real-earnings row exists for the newest month.

- Take the latest period per series (`end_year`/`end_period`), never a global maximum over the data. In the clean tables, `where preliminary` is the latest release ([clean_tables.md](clean_tables.md#the-latest-data)).
- For full industry detail use the previous month, which all monthly series share (still preliminary), or the month before for a cross-section without `P`.
- An absent row for the latest month means "not yet published", not zero and not suppressed.

### Annual benchmark

Once a year the sample-based level for March is replaced by a near-universe count and the surrounding months are re-estimated ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [technical notes](https://www.bls.gov/web/empsit/cestn.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)):

- **Universe count.** About 97% QCEW (unemployment insurance tax records); the remaining 3%, jobs not covered by UI, is estimated from other sources.
- **Timing.** Published with the first preliminary January estimates in the February release; the March 2025 benchmark came out on 2026-02-11. The preliminary figure BLS announces in late summer ([release](https://www.bls.gov/news.release/prebmk.htm)) does not change the files.
- **Window.** Unadjusted data are revised for 21 months (for the March 2025 benchmark, April 2024 to December 2025): the March difference is spread linearly back over the 11 preceding months, and April onward is recomputed from the new March level. Adjusted data are revised for 5 years (January 2021 to December 2025), longer for reconstructed series.
- **Scope.** Only employment is benchmarked. PE and WE follow through their ratios to AE; hours and earnings change only where employment weights change.
- **Size.** The March 2025 revision to unadjusted total nonfarm was -862,000 (-0.5%); earlier years are in the [benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm). The preliminary estimate for March 2026, announced 2026-08-28, is -79,000 (-0.1%).

A level comparison across a benchmark month within one vintage is clean, but growth rates for the 21 months before the latest benchmark-covered December differ between vintages, and the months after the last benchmarked March rest on sample plus birth-death forecasts only.

## Missing values and footnotes

CES national has no disclosure suppression: a series either exists with a value in every period of its span or is not published at all. An industry that fails the publication standards is removed as a whole series, with its history, at the annual review ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm), [HOM data sources](https://www.bls.gov/opub/hom/ces/data.htm)), so `raw.bls.ces.series` lists only live series and `end_year` is always the current year.

Checked: every monthly series has a row for every month between its catalogue begin and end, and every quarterly-average series a row for every quarter end, on all 22,049 series (2026-11-10 upload). The two exceptions are absent rows (not nulls): `CEU00000000C2` has no 1982 `M05` and `CEU00000000C3` no 1981 `M02`. Annual averages (`M13`) exist for exactly the series-years with 12 monthly rows.

The only null values, and all footnotes other than `P` and the series footnote `I`, come from one event.

### The 2025 lapse in appropriations

Federal appropriations lapsed from 2025-10-01 to 2025-11-12. October 2025 CES estimates were published together with November data on 2025-12-16, and October 2025 real earnings were never produced because the October CPI could not be collected ([revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm); footnote texts in [ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote)):

| Footnote | Raw rows (2026-11-10 upload) | Where | Raw `value` | In the clean tables |
|---|---:|---|---|---|
| `A` data unavailable | 3,902 | 2025 `M10` on every real earnings series (`12`, `13`, `31`, `32`; both adjustments; 3,900 rows), `CEU00000000C1` 2025 `M10`, `CEU00000000C2` 2025 `M09` | null | Null cells; no flag (the footnote is exactly the nulls) |
| `B` annual average omits October | 1,950 | 2025 `M13` on every unadjusted real earnings series | present (an 11-month average) | `annual.real_earnings_omit_october` |
| `D` annual average omits one observation | 2 | 2025 `M13` on `CEU00000000C1` and `C2` | present | Not carried (rate annual averages stay in raw) |
| `E` impacted by the lapse | 7 | 2025 `M09`-`M11` on the four rate series | present | Values kept; no flag |
| `E,F` impacted; initial release of October 2025 data | 1 | `CEU00000000C2` 2025 `M10` | present | Value kept; no flag |

- Null `value` and footnote `A` coincide exactly.
- Nominal employment, hours and earnings for October 2025 exist and carry no footnote.
- `footnote_codes` can hold a comma-separated list (`E,F`): test membership, not equality.

## Classification vintages

CES history is rebuilt on the current industry classification at each NAICS revision (2008, 2012, 2018 and 2023 releases; dates in the [CES industry classification overview](https://www.bls.gov/ces/naics/)), so one vintage of the files is internally consistent, but `industry_code` values and their content change between vintages.

- **Everything is on NAICS 2022**, including years before NAICS existed. About 10% of CES employment was reclassified in 2023, mostly in retail trade and information (`50511000` became `50513000`; `55523110` and `55523120` merged into `55523150`). History was reconstructed with March 2022 ratios held constant back in time, usually to 1990, so the pre-2022 path of a redefined industry is an approximation ([NAICS 2022 in CES](https://www.bls.gov/ces/naics/naics-2022.htm), [Monthly Labor Review, 2024](https://www.bls.gov/opub/mlr/2024/article/reconstruction-of-ces-time-series-implementing-the-naics-2022-redefinitions.htm)).
- **Before 2003 everything is a NAICS-basis reconstruction**, which is why most detailed series start in 1990 and only aggregates reach 1939. The SIC-based series are a separate frozen database, [not collected](../../../sourcing/bls/CES_current_employment_statistics_national.md#not-collected).
- **Do not join `raw.bls.ces.industry` from one vintage to data from another**: a saved `industry_code` may be absent or mean something else.
- A NAICS 2027 revision has been proposed by OMB ([Federal Register, 2026-07-13](https://www.govinfo.gov/content/pkg/FR-2026-07-13/pdf/2026-14086.pdf)). BLS adoption timing for CES is unverified.

## Other breaks

| When | What | Source |
|---|---|---|
| 2006 `M03` | First observation of every AE hours and earnings series; use PE series for longer histories | [HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm) |
| 2007 | Tips added to the payroll definition for most private service-providing industries (level effect unverified in the data) | [HOM history](https://www.bls.gov/opub/hom/ces/history.htm) |
| 2024-12-06 | Rate series `C1`, `C2`, `C3`, `RR` added with history from 1981 and 2009; `data_type_code` is no longer all numeric | [Notice](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm) |
| 2025-10 | Lapse in appropriations ([above](#the-2025-lapse-in-appropriations)) | [Revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) |
| 2026-01 | Birth-death model begins to use current sample information each month: a method break no row records | [Birth-death page](https://www.bls.gov/web/empsit/cesbd.htm) |
| Every February | The annual sample review can add or drop published series, so the series set differs between vintages | [Benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [publication changes](https://www.bls.gov/web/empsit/cesnewseries.htm) |

## References

| Document | What it covers |
|---|---|
| [HOM: concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) | Definitions of employment, AE, PE, WE, hours, earnings, real earnings, indexes, diffusion indexes |
| [HOM: calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Estimators, birth-death model, derivative-data equations 13-25, seasonal adjustment, benchmark and wedge, series published after the first preliminary release |
| [HOM: design](https://www.bls.gov/opub/hom/ces/design.htm), [data sources](https://www.bls.gov/opub/hom/ces/data.htm) | Sampling frame, stratification; collection, edits, publication screening |
| [HOM: presentation](https://www.bls.gov/opub/hom/ces/presentation.htm) | Publication precision (exhibit 1), start dates, revision cycle |
| [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) | Earnings caveats, collection versus response rate, time to finality, series removal |
| [CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm) | X-13ARIMA-SEATS specification and input files |
| [CES net birth-death model](https://www.bls.gov/web/empsit/cesbd.htm) | Model description and monthly forecasts |
| [Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm) | Confidence interval, establishment versus household survey |
| [Collection-rate series notice (2024-12-06)](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm) | Origin and meaning of `C1`, `C2`, `C3`, `RR` |
| [CES national benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [technical notes](https://www.bls.gov/web/empsit/cestn.htm) | Latest benchmark, revision history table, universe sources, revision windows |
| [Revisions between over-the-month estimates](https://www.bls.gov/web/empsit/cesnaicsrev.htm) | First, second and third estimates since 1979 |
| [2025 lapse: revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) | Cancelled and combined releases for October 2025 |
| [ce.footnote](https://download.bls.gov/pub/time.series/ce/ce.footnote) | Exact footnote texts |
| [CES industry classification overview](https://www.bls.gov/ces/naics/), [NAICS 2022 in CES](https://www.bls.gov/ces/naics/naics-2022.htm) | Dates of each NAICS conversion; reclassified, new and discontinued series |
| [CES notices](https://www.bls.gov/ces/notices/) | Dated corrections, series additions, model changes |
