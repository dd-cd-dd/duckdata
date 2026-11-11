# CES national: measures and methodology

What `value` means for each `data_type_code` and how BLS produces it. The primary source is the [BLS Handbook of Methods, CES National](https://www.bls.gov/opub/hom/ces/) (HOM). Rows marked "checked" were recomputed from `ce.data.0.AllCESSeries` as stamped 2026-11-06, over every series and month where all inputs exist.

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

BLS states that average hourly earnings are not wage rates: they move with the mix of industries, occupations, overtime and part-time work. BLS points to the Employment Cost Index for pure labor-cost change ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)).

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
| `19`, `36` AWH quarterly average | Sum of 3 months of aggregate hours / sum of 3 months of employment | Not checked |
| `20`, `37` Overtime quarterly average | Sum of 3 months of aggregate overtime hours / sum of 3 months of employment | Not checked |
| `26` AE 3-month average change | (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3 on the `S` series, rounded to a whole thousand | Within rounding on all 2,102 rows. Negative on 402 rows |
| `21`-`24` Diffusion index | See [Diffusion indexes](#diffusion-indexes) | - |

Notes:

- **Index base.** The base is 2007 for AE and 2002 for PE, as the `data_type_text` says. The `S` index is the `S` aggregate divided by the base-year mean of the **`U`** aggregate; dividing by the `S` base-year mean reproduces the published `S` index on only about a quarter of rows, the `U` base on about 99% (the rest differ in the last digit, on small industries). (Observation; HOM does not say which base series is used.) An index is therefore not exactly 100 on average over the `S` base year.
- **Real earnings deflators.** AE real earnings use CPI-U and PE real earnings use CPI-W, both on the 1982-84 = 100 base ([HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). `S` series are deflated by a different (seasonally adjusted) CPI than `U` series: the implied deflator for August 2026 is 334.1 (`S`) against 335.0 (`U`) for AE. The CPI itself is not in this dataset.
- **Real earnings arrive later.** They are published with the Real Earnings release on CPI day, not with the Employment Situation, so for some days each month the latest month has nominal but no real earnings rows. See [revisions_and_breaks.md](revisions_and_breaks.md#latest-month-coverage).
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

The 2025 annual averages are irregular: real earnings averages omit October (footnote `B`) and two collection-rate averages omit one month (footnote `D`). See [revisions_and_breaks.md](revisions_and_breaks.md#the-2025-lapse-in-appropriations).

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

The row for month *t* in `C1` is the rate when month *t* was first published, in `C2` when it was revised a month later, in `C3` two months later. The three series therefore end one month apart (`C1` at the latest month, `C2` one earlier, `C3` and `RR` two earlier). In the 2026-11-06 files the latest values are 59.7 (`C1`, October 2026) and 34.6 to 64.0 over the life of `RR`. BLS corrected some historical response rates on 2025-02-07 ([notice](https://www.bls.gov/ces/notices/2025/response-rate-corrections-in-bls-database.htm)).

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
| Aggregation | Basic cells sum upward to total private and total nonfarm. See [series_id_and_classifications.md](series_id_and_classifications.md#supersectors-and-the-aggregation-hierarchy) |
| Benchmark | Once a year the March level is replaced by a near-census count, mainly QCEW. See [revisions_and_breaks.md](revisions_and_breaks.md#annual-benchmark) |

## Seasonal adjustment

- Method: X-13ARIMA-SEATS, run concurrently, meaning factors are re-estimated every month with the newest data ([CES seasonal adjustment](https://www.bls.gov/web/empsit/cesseasadj.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)).
- AE is adjusted directly at detailed levels (mostly 4-, 5- and 6-digit); higher levels are the sum of adjusted components, not a direct adjustment of the total. PE, hours and earnings are adjusted directly at the 3-digit level in manufacturing and at major-sector level elsewhere; WE at major-sector level.
- Consequence: an `S` aggregate equals the sum of its `S` components at the aggregation level, but adjusting the `U` aggregate yourself will not reproduce the published `S` value.
- Special adjustments are made for the 4- versus 5-week interval between survey reference periods, pay-period length (hours and earnings), floating holidays, poll workers and construction weather ([Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm), [HOM calculation](https://www.bls.gov/opub/hom/ces/calculation.htm)).

### Footnote `I` on `ces.series`

`ces.series.footnote_codes` = `I` ("Seasonally Adjusted Independently") is set on 8,272 of the 11,027 `S` series and on no `U` series. HOM calculation defines it: the lowest-level `S` series published with the first preliminary estimates are the ones summed into higher levels; "the series published after the release of first preliminary estimates are seasonally adjusted directly but are not used in aggregation", and those are flagged as independently adjusted in the database.

So `I` carries two facts:

1. The series is not a building block of any `S` aggregate, and `S` series flagged `I` need not sum to their published `S` parent.
2. The series is (almost always) one that is first published a month late. In the 2026-11-06 files, 8,254 of the 8,272 `I` series stop at September while the unflagged monthly `S` series reach October. The match is not exact: 18 `I` series do have October (16 for `31336001` Motor vehicles and parts, plus AE for `55522110` Commercial banking and `60561320` Temporary help services), and 35 unflagged non-real-earnings series stop at September.

## Reliability

- The 90% confidence interval on the monthly change in total nonfarm employment is about plus or minus 122,000 ([Employment Situation technical note](https://www.bls.gov/news.release/empsit.tn.htm); October 2026 edition). Sampling error only.
- Mean absolute revision from first to third estimate of the monthly `S` change in total nonfarm is 56,000 for 1979 to present ([revision tables](https://www.bls.gov/web/empsit/cesnaicsrev.htm)).
- The annual benchmark revision, BLS's proxy for total survey error, has averaged 0.2% in absolute terms over the last ten years ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm)).
- Standard errors by industry are published on the CES variance pages linked from HOM calculation. They are not in the flat files.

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
