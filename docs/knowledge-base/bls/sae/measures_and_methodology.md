# SAE measures and methodology

What the numbers in `lake.raw.bls.sae.data_1_alldata.value` mean and how BLS produces them. The primary source throughout is the [BLS Handbook of Methods, CES State and Area](https://www.bls.gov/opub/hom/sae/) (HOM). Checks marked "lake" were run on the vintage stamped 2026-10-20.

## Concepts

From [HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm) and the [SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm):

| Concept | Definition | Consequence |
|---|---|---|
| Employment | Number of jobs on establishment payrolls: persons who received pay for any part of the pay period that includes the 12th of the month | A person with two employers is counted twice. Not comparable to household-survey employment (people, by residence) |
| Place | Jobs are counted where the establishment is (place of work) | Commuters count in the area where they work |
| All employees (AE) | Everyone on the payroll, including salaried corporate officers | - |
| Production and nonsupervisory employees (PE) | Production and related workers in manufacturing and in mining and logging; construction workers in construction; nonsupervisory employees in private service-providing industries | PE is a subset of AE with an industry-dependent definition |
| Not counted | Sole proprietors, unincorporated self-employed, unpaid family and volunteer workers, farm workers, private-household workers, military, and staff of some intelligence agencies; persons on unpaid leave or on strike for the whole pay period | "Nonfarm payroll" is narrower than total employment |
| Hours | Hours for which pay was received during the pay period, including overtime, paid leave and standby time | Hours paid, not hours worked or scheduled |
| Payroll | Gross regular pay before deductions, including overtime, paid leave and commissions paid at least monthly | Excludes irregular bonuses, retroactive pay, benefits and employer payroll taxes |
| Hours and earnings scope | Private-sector workers only | No government hours or earnings exist (lake: 0 series under supersector `90` other than type `01`) |

BLS states that average hourly earnings are averages, not wage rates, and are affected by changes in the mix of workers and hours.

## Units and derived measures

| `data_type_code` | Unit, decimals | Definition |
|---|---|---|
| `01`, `06` | Thousands of jobs, 1 | Level estimate. Resolution is 100 jobs |
| `02`, `07` | Hours per week, 1 | AWH = aggregate weekly hours / employees paid |
| `03`, `08` | Dollars per hour, 2 | AHE = aggregate payroll normalized to a weekly equivalent / aggregate weekly hours |
| `11`, `30` | Dollars per week, 2 | AWE = AWH x AHE |
| `26` | Thousands of jobs, 1 | (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3, computed on the seasonally adjusted `01` series |
| `21`-`24` | Index 0-100, 1 | Diffusion index, see below |

Checks against the lake:

- **Type `26`**: recomputing `(AE[t] - AE[t-3]) / 3` from the matching `S` type `01` series reproduces all 235,086 published values to the rounding digit. The label "3-month average change" therefore means the average monthly change over the last three months, not a change in a 3-month average. It starts in `M04` of a series' first year because it needs the level three months earlier. Range observed: -905.5 to 282.8.
- **Weekly earnings**: `round(AWH * AHE, 2)` from the published types `02` and `03` equals the published type `11` within one cent on 98.6% of monthly rows; the rest differ (up to $2.56) because BLS multiplies unrounded values. Type `11` carries no information beyond `02` and `03`.
- **Annual average (`period` `M13`)**: for employment, the HOM gives "sum of monthly estimates divided by 12". The mean of the twelve published months, rounded to one decimal, equals `M13` on 98.2% of type `01` rows and is within 0.05 on all (BLS averages unrounded values). For average weekly earnings the HOM defines the annual average as annual aggregate payroll over annual employment, so hours and earnings `M13` values are employment-weighted, not simple means of the months ([HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm)).

### Diffusion indexes

A diffusion index summarises how widespread job growth is across areas. Each area is assigned 100 if its seasonally adjusted total nonfarm employment rose over the span, 50 if unchanged, 0 if it fell; the index is the mean of the assigned values. Above 50 means employment rose in more areas than it fell ([HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm)).

| Series | Unit of the average | Span |
|---|---|---|
| `SMS000000000000000` + `21`/`22`/`23`/`24` | The 50 states and DC (51 units; published values are multiples of 100/102, e.g. 79.4) | 1, 3, 6, 12 months |
| `SMS999999900000000` + `21`/`22`/`23`/`24` | "All metropolitan statistical areas" per the HOM. Whether divisions and Puerto Rico MSAs are counted is not stated (unverified) | 1, 3, 6, 12 months |

Unlike the national CES diffusion index, which averages over industries, the unit here is geography. The indexes were first published in 2020 with history back to 1991 ([HOM history](https://www.bls.gov/opub/hom/sae/history.htm)). They are not weighted by employment: Wyoming counts as much as California.

## How the estimates are made

From [HOM design](https://www.bls.gov/opub/hom/sae/design.htm) and [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm):

1. **Frame and sample.** The frame is the QCEW-based Longitudinal Database of UI-covered establishments, covering about 97% of in-scope employment. The sample is stratified by state, industry (13 groups) and size (8 classes); worksites are clustered by UI account. Government employment is largely obtained as full payroll counts rather than sampled.
2. **All-employee estimate (link relative).** Within an estimating cell,

   AE<sub>t</sub> = AE<sub>t-1</sub> x (weighted employment of matched sample in month t / the same in month t-1) + net birth-death forecast + noncovered employment adjustments.

   The estimate is a chain: each month's level is last month's level times the sample's rate of change. Levels are anchored only at benchmarks; between benchmarks errors accumulate, which is what the annual benchmark removes.
3. **Birth-death model.** New and closed businesses are not in the sample in time, so a forecast of their net employment (ARIMA on QCEW history; state forecasts are raked to the national CES forecast) is added each month. Changed with January 2026 data to use current sample information ([notice](https://www.bls.gov/sae/notices/2025/upcoming-changes-to-the-establishment-survey-birth-death-model.htm)).
4. **PE, hours and earnings.** PE = AE x an estimated PE-to-AE ratio. The ratio, AWH and AHE are estimated with a "weighted difference link and taper" estimator: a composite of 0.9 x last month's estimate (moved by the sample change) and 0.1 x the current sample value. These series are therefore smoothed and react with a lag.
5. **Small domains.** Domains with too little sample for the direct estimator are estimated with a small-area model (third generation, since January 2022 estimates). About 46% of state and area series are model-based ([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)). The data do not flag which.
6. **Aggregation.** Published aggregates are sums of their component cells. States are estimated independently of the national CES; BLS does "not force" state estimates to sum to national totals and compiles no sum-of-states series ([state release technical note](https://www.bls.gov/news.release/laus.tn.htm)).
7. **Benchmark.** Once a year sample-based levels are replaced with QCEW counts plus noncovered employment; see [revisions_and_breaks.md](revisions_and_breaks.md).

## What gets published

Publication rules explain the shape of `sae.series` ([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)):

| Domain | Guaranteed employment series |
|---|---|
| Statewide, and MSAs with more than 100,000 nonfarm jobs | Total nonfarm, total private, goods-producing, service-providing, private service-providing, mining and logging and construction (separately or combined as `15`), manufacturing, wholesale, retail, transportation and utilities, information, financial activities, professional and business services, education and health, leisure and hospitality, other services, federal, state and local government |
| MSAs with fewer than 100,000 jobs | The aggregates and total government only |
| Anything more detailed | Published only if a sufficiency test is met: at least 30 unique UI accounts in the sample, or universe employment of at least 3,000 with at least 50% covered by the sample. Reviewed annually |

Hours and earnings are much thinner than employment (counts in [series_id_and_classifications.md](series_id_and_classifications.md)). Collection of all-employee hours and payroll began in 2006 and official state and area AE hours and earnings were first released in 2010 ([HOM history](https://www.bls.gov/opub/hom/sae/history.htm)); in the lake the earliest `begin_year` for types `02`/`03`/`11` is 2007.

Confidentiality: BLS reviews series for disclosure risk and removes or models those that fail rather than suppressing individual cells ([HOM presentation](https://www.bls.gov/opub/hom/sae/presentation.htm)). Consistently, the data contain no suppression footnote.

## Seasonal adjustment

From the [SAE seasonal adjustment page](https://www.bls.gov/sae/seasonal-adjustment/) and [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm):

- Software: X-13ARIMA-SEATS.
- **Two-step method.** A state series is a hybrid: benchmarked months are universe counts, later months are sample estimates, and the two have different seasonal patterns. BLS adjusts the two segments separately with their own factors and splices them "at the October re-estimate point".
- **Concurrent adjustment** since January 2018 data: factors are re-estimated every month using all data up to the current month. An `S` series can therefore change for months that the `U` series left untouched.
- **Aggregates.** Statewide total private, goods-producing, service-providing and private service-providing are sums of adjusted components, so they carry no factors of their own. Metro total nonfarm is adjusted directly and is not a sum of industries.
- **Revision span.** `S` history is revised for the most recent five years once a year, at the benchmark.
- **Calendar effects.** Models adjust for whether there were 4 or 5 weeks between survey reference periods.

`S` and `U` series of the same cell are separate rows with separate `series_id`s. Use `U` for comparisons with QCEW (which is not seasonally adjusted) and for annual averages; use `S` for month-to-month change.

## Reliability

- Sampling error: BLS publishes standard errors from generalized variance functions, by state and supersector and for metro total nonfarm ([reliability page](https://www.bls.gov/sae/additional-resources/reliability-of-state-and-area-estimates.htm)). They are not in the flat files.
- Nonsampling error: the benchmark revision is BLS's main accuracy measure for employment. For the 2025 benchmark the mean absolute revision of statewide total nonfarm was 0.9% (range -3.7% to 1.4%), and 1.2% for metro areas ([benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)). Month-to-month changes in a state are often smaller than this.
- Detailed-industry and small-area series are the least reliable, both because of sample size and because of the 100-job resolution.
