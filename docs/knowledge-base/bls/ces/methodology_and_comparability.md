# CES national: methodology and comparability

What `value` means for each `data_type_code`, how BLS produces and revises it, and where the series are not
comparable over time. The primary source is the [BLS Handbook of Methods, CES National](https://www.bls.gov/opub/hom/ces/)
(HOM). Rows marked "checked" were recomputed from `ce.data.0.AllCESSeries` as stamped 2026-11-10 13:30 UTC, over every
series and month where all inputs exist. The mechanics of fetching are in the
[sourcing file](../../../sourcing/bls/CES_current_employment_statistics_national.md).

## Concepts

From [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) and the [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm):

| Concept | Definition | Consequence |
|---|---|---|
| Employment | Number of jobs: persons on establishment payrolls who received pay for any part of the pay period that includes the 12th of the month | A person on two payrolls is counted twice. Paid leave counts; unpaid leave, layoff or a strike lasting the whole pay period does not |
| Scope ("nonfarm payroll") | Excludes sole proprietors, the unincorporated self-employed, unpaid family and volunteer workers, farm workers, private-household workers, the military and staff of some intelligence agencies | Narrower than household-survey employment |
| All employees (AE) | Everyone on the payroll, including salaried corporate officers | - |
| Women employees (WE) | Women on the payroll | Published for fewer industries than AE |
| Production and nonsupervisory employees (PE) | Production and related employees in manufacturing and in mining and logging; construction employees in construction; nonsupervisory employees in private service-providing industries | The definition depends on the industry. About 82% of private AE (2026 `M09`, `S`: 110.8 of 135.8 million) |
| Hours | Hours for which pay was received in the pay period, including overtime, paid leave and standby time | Hours paid, not hours worked or scheduled |
| Overtime hours | Hours paid at a premium rate; collected for manufacturing only | Overtime measures exist only under supersectors `30`, `31`, `32` |
| Payroll | Gross pay before deductions, including overtime pay, paid leave and commissions paid at least monthly | Excludes irregular bonuses, retroactive pay, payments in kind, employer-paid benefits and employer payroll taxes |
| Hours and earnings scope | Private sector only | No government (`90`), total nonfarm (`00`) or service-providing (`07`) hours or earnings series |

BLS states that average hourly earnings are not wage rates: they move with the mix of industries, occupations, overtime and part-time work. BLS points to the Employment Cost Index for pure labor-cost change ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). Example: total private adjusted AHE rose from 28.73 (March 2020) to 30.04 (April 2020), +4.6%, while employment fell 15.3% (128,068,000 to 108,517,000).

## Units and precision

| Data types | Unit | Decimals |
|---|---|---|
| `01`, `06`, `10` | Thousands of jobs | 0 for the 18 supersector-level aggregates listed in exhibit 1 of [HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm) and for federal, state and local government totals; 1 elsewhere |
| `02`, `04`, `07`, `09`, `19`, `20`, `36`, `37` | Hours per week | 1 |
| `03`, `08`, `11`, `15`, `30`, `33` | Current dollars (per hour or per week) | 2 |
| `12`, `13`, `31`, `32` | Constant 1982-84 dollars | 2 |
| `16`, `17`, `34`, `35` | Index, base-year average = 100 | 1 |
| `21`-`24` | Diffusion index, 0 to 100 | 1 |
| `25`, `26` | Thousands of jobs | 0 |
| `56`, `58`, `81`, `83` | Thousands of hours per week | 0 |
| `57`, `82` | Thousands of dollars per week | 0 |
| `C1`, `C2`, `C3`, `RR` | Percent | 1 |

A one-decimal employment series has a resolution of 100 jobs. In the data the whole-thousand industries are all 16 at `display_level` 0 to 2 plus `31000000`, `32000000` and the three government totals (21 for `01` and `10`; the 15 of them that have `06`). The zero-decimal rule for the three government totals (`90910000`, `90920000`, `90930000`) is observed in the data and is not in the HOM exhibit.

## Derived measures

Only employment (AE, PE, WE), average weekly hours, average weekly overtime hours and average hourly earnings are estimated from the sample. Everything else is arithmetic on those, defined in the "Derivative data" section of [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm). `EMP` is `01` for AE measures and `06` for PE measures.

| Data type (AE / PE) | Formula | Checked |
|---|---|---|
| `11` / `30` Average weekly earnings | AWH x AHE (`02` x `03`; `07` x `08`) | Published value equals the product of the published inputs to within half a cent on all 672,070 rows |
| `56` / `81` Aggregate weekly hours | EMP x AWH | Within 0.5% everywhere (inputs are rounded) |
| `57` / `82` Aggregate weekly payrolls | EMP x AWH x AHE = aggregate hours x AHE | Within 0.1% everywhere |
| `58` / `83` Aggregate weekly overtime hours | EMP x average weekly overtime hours | Within 2% (overtime hours have one decimal) |
| `15` / `33` AHE excluding overtime | payroll / (aggregate hours + aggregate overtime hours / 2), i.e. AHE x AWH / (AWH + overtime / 2). Assumes overtime is paid at time and a half; no other premium is removed. Manufacturing only | Within 1 cent on all 82,222 rows |
| `16` / `34` Index of aggregate weekly hours | 100 x aggregate hours / mean of the 12 monthly aggregate hours of the base year | See note below |
| `17` / `35` Index of aggregate weekly payrolls | 100 x aggregate payrolls / mean of the 12 monthly aggregate payrolls of the base year | See note below |
| `13` / `32` Real AHE | AHE / CPI x 100 | Implied CPI is the same across industries in a month |
| `12` / `31` Real AWE | AWE / CPI x 100 | Same |
| `25` AE quarterly average | Mean of the 3 monthly `S` values of the quarter | Within rounding on all rows |
| `19`, `36` AWH quarterly average | Sum of 3 months of aggregate hours / sum of 3 months of employment | Exact to one decimal on all 164 (`19`) and 602 (`36`) rows |
| `20`, `37` Overtime quarterly average | Sum of 3 months of aggregate overtime hours / sum of 3 months of employment | Exact to one decimal on all 82 (`20`) and 283 (`37`) rows |
| `26` AE 3-month average change | (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3 on the `S` series, rounded to a whole thousand | Within rounding on all 2,102 rows. Negative on 402 rows |
| `21`-`24` Diffusion index | See [Diffusion indexes](#diffusion-indexes) | - |

Notes:

- **Index base.** The base is 2007 for AE and 2002 for PE, as the `data_type_text` says. The `S` index is the `S` aggregate divided by the base-year mean of the **`U`** aggregate; for the all-employee hours index (`16`) the `U` base reproduces the published `S` value to the tenth on 129,068 of 135,641 rows and within 0.1 on all but 58, the `S` base on 29,802; for the production index (`34`), 190,435 against 72,381 of 200,394. (Observation; HOM does not say which base series is used.) An index is therefore not exactly 100 on average over the `S` base year.
- **Real earnings deflators.** AE real earnings use CPI-U and PE real earnings use CPI-W, both on the 1982-84 = 100 base ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). `S` series are deflated by a different (seasonally adjusted) CPI than `U` series: the implied deflator for August 2026 is 334.1 (`S`) against 335.0 (`U`) for AE. The CPI itself is not in this dataset.
- **Real earnings arrive later.** They are published with the Real Earnings release on CPI day, not with the Employment Situation, so for some days each month the latest month has nominal but no real earnings rows. See [latest-month coverage](#latest-month-coverage).
- **Recomputing from published values** reproduces derived series only to rounding. BLS computes them from unrounded estimates.

### Annual averages (`M13`)

`M13` rows exist only on `U` series, for complete calendar years, and not for data type `24`. They are not all simple means ([HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm), equation 13):

| Measure | Annual average | Checked |
|---|---|---|
| Employment (`01`, `06`, `10`) | Sum of 12 months / 12 | Within rounding |
| AWH, overtime hours | Sum of 12 months of aggregate hours / sum of 12 months of employment (employment-weighted) | Within rounding; a simple mean of the monthly AWH is off by up to 2.7 hours |
| AHE | Sum of 12 months of aggregate payrolls / sum of 12 months of aggregate hours (hours-weighted) | Within half a cent; a simple mean is off by up to $2.50 |
| AWE | Annual AWH x annual AHE | Within rounding of the inputs |
| Real earnings | Annual AWE or AHE / annual average CPI x 100 | Not checked |

The 2025 annual averages are irregular: real earnings averages omit October (footnote `B`) and two collection-rate averages omit one month (footnote `D`). See [the 2025 lapse](#the-2025-lapse-in-appropriations).

### Quarterly averages

Data types `19`, `20`, `25`, `36`, `37` are `S` only and have rows only at `M03`, `M06`, `M09` and `M12`; the row at the quarter-end month is the average of the quarter, not a monthly value. The other eight months have no row, so these 11 series appear to "skip" months in any per-month series count.

### Diffusion indexes

From [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) and [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm):

- For each component industry, compare AE employment with its level 1, 3, 6 or 12 months earlier. Score 100 for an increase, 50 for no change, 0 for a decrease. The index is the mean score.
- Components are the 4-digit NAICS AE series (the 3-digit series where that is the lowest published level). There are two indexes per span: total private (`05000000`) and manufacturing (`30000000`).
- The 1-, 3- and 6-month spans use `S` data and are stored as `S` series (`21`, `22`, `23`). The 12-month span uses `U` data and is stored as a `U` series (`24`).
- 50 means as many industries grew as shrank. The index says nothing about the size of the changes. It is not a percent-increasing figure, because unchanged industries count half.
- The value is an index attached to an industry code, not an employment level; filter these data types out before aggregating by `industry_code`.

### Collection and response rates

Four `U` series describe the survey, not the economy ([notice of 2024-12-06](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm), definitions in the [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)):

| Series | Meaning |
|---|---|
| `CEU00000000C1`, `C2`, `C3` | Collection rate for total nonfarm at the first, second and third (final) closing for the reference month: responding reporting locations / locations selected, after removing out-of-business units, prior refusals and units delinquent for more than 6 months |
| `CEU05000000RR` | Response rate for total private at the third closing: responding UI accounts / UI accounts selected, with refusals and long-term delinquents kept in the denominator |

The row for month *t* in `C1` is the rate when month *t* was first published, in `C2` when it was revised a month later, in `C3` two months later. The three series therefore end one month apart (`C1` at the latest month, `C2` one earlier, `C3` and `RR` two earlier). In the 2026-11-10 files the latest values are 59.7 (`C1`, October 2026) and 34.6 to 64.0 over the life of `RR`. BLS corrected some historical response rates on 2025-02-07 ([notice](https://www.bls.gov/ces/notices/2025/response-rate-corrections-in-bls-database.htm)).

## How the estimates are produced

Summary of [HOM design](https://www.bls.gov/opub/hom/ces/design.htm), [HOM data sources](https://www.bls.gov/opub/hom/ces/data.htm) and [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm):

| Step | Method |
|---|---|
| Frame | The BLS Longitudinal Database, built from QCEW (state unemployment insurance tax records) |
| Sample | About 119,000 businesses and government agencies covering about 622,000 worksites ([ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)). Stratified by state, industry and size, clustered by UI account. Government is largely a full count rather than a probability sample |
| Coverage | BLS pages disagree: "about 26 percent" of universe employment ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)), "approximately one-third of all nonfarm payroll jobs" ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)); both fetched 2026-11-09 |
| AE estimator | Weighted link relative: last month's estimate x (weighted current-month employment / weighted prior-month employment of units reporting in both months), plus a net birth-death forecast |
| Birth-death model | Compensates for firm openings and closings the sample cannot see. Two parts: failed-to-report units are imputed the sample trend, and an ARIMA model on QCEW history forecasts the residual. Forecasts are not seasonally adjusted and can be negative ([birth-death page](https://www.bls.gov/web/empsit/cesbd.htm)) |
| PE and WE | AE x an estimated ratio (PE-to-AE, WE-to-AE) |
| Hours and earnings | Sample ratios (hours per employee, payroll per hour) moved forward by matched-sample change; aggregated upward weighted by employment (AWH) and by aggregate hours (AHE) |
| Aggregation | Basic cells sum upward to total private and total nonfarm. See [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#supersectors-and-the-aggregation-hierarchy) |
| Benchmark | Once a year the March level is replaced by a near-census count, mainly QCEW. See [Annual benchmark](#annual-benchmark) |

## Seasonal adjustment

- Method: X-13ARIMA-SEATS, run concurrently, meaning factors are re-estimated every month with the newest data ([CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)).
- AE is adjusted directly at detailed levels (mostly 4-, 5- and 6-digit); higher levels are the sum of adjusted components, not a direct adjustment of the total. PE, hours and earnings are adjusted directly at the 3-digit level in manufacturing and at major-sector level elsewhere; WE at major-sector level.
- Consequence: an `S` aggregate equals the sum of its `S` components at the aggregation level, but adjusting the `U` aggregate yourself will not reproduce the published `S` value.
- Special adjustments are made for the 4- versus 5-week interval between survey reference periods, pay-period length (hours and earnings), floating holidays, poll workers and construction weather ([Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)).

### Footnote `I` on `ces.series`

`ces.series.footnote_codes` = `I` ("Seasonally Adjusted Independently") is set on 8,272 of the 11,027 `S` series and on no `U` series. HOM calculation defines it: the lowest-level `S` series published with the first preliminary estimates are the ones summed into higher levels; "the series published after the release of first preliminary estimates are seasonally adjusted directly but are not used in aggregation", and those are flagged as independently adjusted in the database.

So `I` carries two facts:

1. The series is not a building block of any `S` aggregate, and `S` series flagged `I` need not sum to their published `S` parent.
2. The series is (almost always) one that is first published a month late. In the 2026-11-10 files, 8,254 of the 8,272 `I` series stop at September. The match is not exact: 18 `I` series do have October (16 for `31336001` Motor vehicles and parts, plus AE for `55522110` Commercial banking and `60561320` Temporary help services), and 35 unflagged series other than real earnings and the 11 quarterly averages stop at September.

## Reliability

- The 90% confidence interval on the monthly change in total nonfarm employment is about plus or minus 122,000 ([Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm); October 2026 edition). Sampling error only. 15 of the 24 adjusted over-the-month changes from 2024-11 to 2026-10 lie inside that band (range -156,000 to +237,000).
- Mean absolute revision from first to third estimate of the monthly `S` change in total nonfarm is 56,000 for 1979 to present ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)).
- The annual benchmark revision, BLS's proxy for total survey error, has averaged 0.2% in absolute terms over the last ten years ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)).
- Standard errors by industry are published on the CES variance pages linked from HOM calculation. They are not in the flat files.

## Revisions

### Every pull is a vintage

BLS overwrites the whole database at each release and keeps no earlier values in LABSTAT ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). The lake tables are replaced whole, so `dd_as_at_date` (the file's `Last-Modified`, constant within a table) is the only vintage marker (no earlier CES upload is in the lake, so first prints such as August 2026's first +133,000 cannot be reproduced from it), and nothing in a row says whether or when it was revised: `dd_effective_date` is the nominal first-release month of the row's period (the month after the reference month) and a revision never moves it. Three overlapping revision cycles apply:

| Cycle | When | What changes | Marker in the data |
|---|---|---|---|
| Monthly sample revisions | Every Employment Situation release | The two months before the new month | `footnote_codes` `P` on the latest two months |
| Concurrent seasonal adjustment | Every release | `S` values of the same recent months (factors are re-estimated with each new month) | None |
| Annual benchmark | February release (January data) | `U`: 21 months. `S`: 5 years. More where a series is reconstructed | None |

Plus unscheduled corrections and reconstructions, announced on the [CES notices page](https://www.bls.gov/ces/notices/).

### Monthly cycle

Each month is published three times ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm), [ce.txt](https://download.bls.gov/pub/time.series/ce/ce.txt)):

| Release | Lag after the reference month | Status | Footnote |
|---|---|---|---|
| First preliminary | About 3 weeks | Based on the sample received so far | `P` |
| Second preliminary | + 1 month | More reports, corrected reports | `P` |
| Third ("final sample-based") | + 2 months | Held until the next benchmark | none |

"Final" means final until the benchmark, not final. BLS notes it can take nearly two years before a `U` estimate stops changing, and five for `S` ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)).

Observed: `P` is on 23,889 rows, all in 2026 `M09` (22,045) and `M10` (1,844). 2026 `M08`, which carried `P` in the previous upload, has none. The only rows in those months without `P` are on the collection-rate series `CEU00000000C1` (`M09`, `M10`) and `CEU00000000C2` (`M09`).

Size of the monthly revisions for the total nonfarm `S` over-the-month change, 1979 to present: mean absolute revision 56,000 from first to third estimate ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)).

#### Latest-month coverage

The newest month does not exist for most series. In the 2026-11-10 files only 1,845 of 22,049 series have a 2026 `M10` row:

| `ces.series.end_period` (all `end_year` 2026) | Series | Which |
|---|---:|---|
| `M10` | 1,845 | 925 `S`, 920 `U` |
| `M09` | 20,202 | Everything else, including the 11 quarterly-average series |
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

**2. Real earnings wait for the CPI.** Data types `12`, `13`, `31`, `32` are released with the Real Earnings news release on CPI day, usually the week after the Employment Situation ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm)). Between the two releases, no real earnings row exists for the newest month, at any level. After it, real earnings reach the newest month for exactly the industries that have its nominal earnings: in the 2026-11-10 files 38 per adjustment for all employees, 36 for production employees (the 296 observations that upload added).

Practical rules:

- Take the latest period per series from `ces.series.end_year`/`end_period`, never from a global maximum over the data table.
- A cross-section "as of the latest month" silently drops about 80% of industries. For full industry detail use the previous month, which all monthly series share (still preliminary), or the month before that for a complete cross-section without `P`.
- An absent row for the latest month means "not yet published", not zero and not suppressed.

### Annual benchmark

Once a year the sample-based level for March is replaced by a near-universe count and the surrounding months are re-estimated ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [technical notes](https://www.bls.gov/web/empsit/cestn.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)):

- **Universe count.** About 97% comes from QCEW (unemployment insurance tax records); the remaining roughly 3%, jobs not covered by UI, is estimated from other sources such as County Business Patterns and the Railroad Retirement Board.
- **Timing.** Published with the first preliminary January estimates in the February release. The March 2025 benchmark was published on 2026-02-11. It left out a first-quarter jump in QCEW taxi and limousine services that "would have increased the benchmark ... by approximately 83,200".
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

### Recovering earlier vintages

The flat files cannot do it. BLS publishes a separate vintage product ([description](https://www.bls.gov/web/empsit/cesvininfo.htm), [downloads](https://www.bls.gov/web/empsit/cesvindata.htm)): for AE at 3-digit NAICS and above, every published value of every reference month since the release of May 2003 data, updated once a year through the month before the most recent benchmark. It is not in the lake. The first, second and third estimates of the total nonfarm change since 1979 are tabulated as HTML ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)).

### Missing values and footnotes

CES national has no disclosure suppression: a series either exists with a value in every period of its span or is not published at all. An industry that fails the publication standards (small sample, low response, dominance by a few reporters) is removed as a whole series at the annual review ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm), [HOM data sources](https://www.bls.gov/opub/hom/ces/data.htm)). Removed series are deleted with their history; `ces.series` lists only live series, which is why `end_year` is always the current year.

Checked on the 2026-11-10 files: between `ces.series.begin_year`/`begin_period` and `end_year`/`end_period` every monthly series has a row for every month and every quarterly-average series a row for every quarter end, and the catalogue's begin and end equal the first and last data row on all 22,049 series. The two exceptions are absent rows (not nulls) on collection-rate series: `CEU00000000C2` has no 1982 `M05` and `CEU00000000C3` no 1981 `M02`. Annual averages (`M13`) exist for exactly the series-years that have 12 monthly rows, so those two years, each series' first partial year and the current year have none.

The only null `value` rows and all footnotes other than `P` come from one event.

#### The 2025 lapse in appropriations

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

### Classification vintages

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

### Other breaks and caveats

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
| 2026-01 | Birth-death model begins to use current sample information each month | A method break at January 2026 that no row records; the modified forecasts are kept unchanged through the two monthly revisions | [Birth-death page](https://www.bls.gov/web/empsit/cesbd.htm), [benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm) |
| Every February | Annual sample review can add or drop published series; reconstructions of individual industries are folded into the benchmark | The series set differs between vintages. The 2025 benchmark moved central-bank employment between two `55` industries | [Benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [publication changes](https://www.bls.gov/web/empsit/cesnewseries.htm) |

### Release calendar

- Employment Situation: 8:30 ET, usually the third Friday after the week containing the 12th of the reference month ([schedule](https://www.bls.gov/schedule/news_release/empsit.htm)).
- Real Earnings: 8:30 ET on CPI day ([schedule](https://www.bls.gov/schedule/news_release/realer.htm)).
- Both restamp the files. Specific upcoming dates are in the sourcing file.

## References

| Document | What it covers |
|---|---|
| [HOM: concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) | Definitions of employment, AE, PE, WE, hours, earnings, real earnings, indexes, diffusion indexes |
| [HOM: calculation](https://www.bls.gov/opub/hom/ces/calculation.htm) | Estimators, birth-death model, derivative-data equations 13-25, seasonal adjustment, benchmark, variance |
| [HOM: design](https://www.bls.gov/opub/hom/ces/design.htm) | Sampling frame, stratification, rotation |
| [HOM: data sources](https://www.bls.gov/opub/hom/ces/data.htm) | Collection modes, edits, publication screening |
| [HOM: presentation](https://www.bls.gov/opub/hom/ces/presentation.htm) | Publication precision (exhibit 1), start dates, revision cycle |
| [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) | Earnings caveats, collection versus response rate, CES versus other programs |
| [CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm) | X-13ARIMA-SEATS specification and input files |
| [CES net birth-death model](https://www.bls.gov/web/empsit/cesbd.htm) | Model description and monthly forecasts |
| [Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm) | Confidence interval, establishment versus household survey |
| [Collection-rate series notice (2024-12-06)](https://www.bls.gov/ces/notices/2024/ces-collection-rates-have-been-added-to-the-online-public-database.htm) | Origin and meaning of `C1`, `C2`, `C3`, `RR` |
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
