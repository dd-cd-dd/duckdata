# SAE methodology and comparability

What the numbers mean, how BLS produces and revises them, and where a long series is not comparable with itself.
The primary source is the [Handbook of Methods, CES State and Area](https://www.bls.gov/opub/hom/sae/) (HOM).
Figures marked "lake" were measured on the upload stamped 2026-10-20 (raw) and the tables built from it
(2026-11-15); the query behind each is in [clean_tables.md](clean_tables.md) or named here.

## Concepts

From [HOM concepts](https://www.bls.gov/opub/hom/sae/concepts.htm) and the [SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm):

| Concept | Definition | Consequence |
|---|---|---|
| Employment | Persons paid for any part of the pay period that includes the 12th | Jobs, not people: someone with two employers counts twice |
| Place | Where the establishment is | Commuters count where they work |
| All employees (AE) | Everyone on the payroll, salaried officers included | |
| Production and nonsupervisory employees (PE) | Production workers in goods industries, construction workers in construction, nonsupervisory employees in private services | A subset of AE with an industry-dependent definition |
| Not counted | Sole proprietors, unincorporated self-employed, unpaid family and volunteer workers, farm and private-household workers, the military; persons unpaid for the whole pay period | "Nonfarm payroll" is narrower than total employment |
| Hours | Hours paid, including overtime, paid leave and standby | Not hours worked |
| Earnings | Gross regular pay before deductions, incl. overtime premiums and commissions paid at least monthly | Excludes irregular bonuses, benefits and employer payroll taxes. An average, not a wage rate: it moves with the mix of workers |
| Scope of hours and earnings | Private sector only | No government hours or earnings exist |

## Measures and their arithmetic

| Data type | Unit, decimals | Definition | Lake |
|---|---|---|---|
| `01`, `06` | Thousands of jobs, 1 | Level estimate | Every value a multiple of 0.1 thousand, so `round(value * 1000)` is exact; a bare cast is wrong on 29,889 values of `01`, `06`, `26`. Range 0.0 to 18,234.0 |
| `02`, `07` | Hours per week, 1 | Aggregate weekly hours / employees | `07` reaches 80.0 (VI manufacturing, 2025 M10-M12), as published |
| `03`, `08` | Dollars per hour, 2 | Weekly-equivalent payroll / aggregate hours | |
| `11`, `30` | Dollars per week, 2 | Weekly hours x hourly earnings | In exact cents `round(02 x 03, 2)` differs from `11` on 3,239 of 225,021 monthly rows (by $0.02 to $2.56, BLS multiplies unrounded values) and `round(07 x 08, 2)` from `30` on 151 of 92,352: weekly earnings are kept as published |
| `26` | Thousands of jobs, 1, S | Average monthly change over the last three months, (AE<sub>t</sub> - AE<sub>t-3</sub>) / 3 on the S `01` series | Recomputes exactly: 235,086 of 235,086. Statewide total nonfarm and total private, metro total nonfarm; no U, no `M13`. Range -905.5 to 282.8 |
| `21`-`24` | Index 0-100, 1, S | Diffusion index over 1, 3, 6, 12 months (below) | 429 months each, 1991-01 on |

Published zeros are real values (790 of type `01` in 10 series, e.g. San Rafael mining and logging; Corvallis and
Eugene-Springfield state government educational services from 2014, below). No hours or earnings value is 0.

### Annual averages (`M13`)

- `M13` (659,020 rows) exists only on U series of the eight level types, through 2025 (no 2026 `M13` yet).
- **Employment**: the exact mean of the 12 published months, rounded half up to 0.1 thousand, on every complete
  series-year (579,171 of 579,171 for `01`, 3,327 of 3,327 for `06`, in integer tenths). A floating-point
  `round(avg(value), 1)` is not safe: 47,839 of those means end in .x5, and it then disagrees with `M13` on about
  10,690 of them, a count that changes between identical runs.
- **Hours and earnings** are weighted annual averages (aggregate hours over employment, aggregate payroll over
  aggregate hours; [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm)), off the simple 12-month mean
  by up to 1.90 hours (AE weekly hours), $1.76 (AE hourly), $25.49 (AE weekly), 5.43 hours, $2.08 and $123.27 (PE).
- **Not always 12 months.** BLS publishes `M13` for 40 partial first years: 21 Puerto Rico total-private AE hours
  and earnings years starting `M04` of 2013 or 2015 (9 months), and 19 PE years of 2005 starting `M02` (11 months);
  7 statewide, 24 metro, 9 division. On all 40 the same cell's employment has 12 months. The clean annual tables
  null them.
- The mean of 12 adjusted months is not the annual average: in integer tenths it differs from `M13` in 1,496 of
  1,908 statewide total-nonfarm state-years (up to 3.6 thousand) and 4,879 of 15,506 metro area-years.
- Annual identities (`00` = `05` + `90`, ...) fail by up to 0.1 thousand, because each average is rounded on its
  own (00 = 05 + 90 on 4,354 of 17,411 area-years).

### Diffusion indexes

Each unit scores 100 if its seasonally adjusted total nonfarm rose over the span, 50 if unchanged, 0 if it fell;
the index is the mean ([HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm)). Unlike the national
CES index, which averages over industries, the unit here is a geography, unweighted. First published in 2020 with
history to 1991 ([HOM history](https://www.bls.gov/opub/hom/sae/history.htm)).

The HOM names the MSA universe only "an aggregate of all metropolitan statistical areas". Measured on the lake,
both universes rebuild exactly for every span and month (3,432 of 3,432): `00` over the 50 states + DC (51 units,
no PR or VI, every value a multiple of 50/51), `99` over the U.S. MSAs with an adjusted value in both compared
months, excluding the 6 Puerto Rico MSAs, the 37 divisions and NYC (386 before Walla Walla enters in 2000, then
387). Over all 431 metro areas only 15 of 429 one-month values match. The rebuild query is in
[clean_tables.md](clean_tables.md#8-rejected-left-out-and-how-to-recompute-it).

## How the estimates are made

From [HOM design](https://www.bls.gov/opub/hom/sae/design.htm) and [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm):

1. **Frame and sample.** The frame is the QCEW-based register of UI-covered establishments. The sample is stratified
   by state, industry and size; government employment is largely full payroll counts. Sample size: about 119,000
   businesses and agencies, 622,000 worksites ([program home](https://www.bls.gov/sae/)); other BLS pages give
   121,000 and 131,000.
2. **All employees.** Last month's estimate times the weighted matched sample's relative change, plus a forecast of
   net business births and deaths (ARIMA on QCEW history, raked to the national forecast; changed with January 2026
   data to use current sample information,
   [notice](https://www.bls.gov/sae/notices/2025/upcoming-changes-to-the-establishment-survey-birth-death-model.htm)).
   Levels are anchored only at benchmarks.
3. **PE, hours and earnings.** PE through an estimated PE/AE ratio; the ratio, hours and earnings with a weighted
   difference link and taper estimator (0.9 on the prior estimate), so they are smoothed and react with a lag.
4. **Small domains.** About 46% of state and area series are model-based (a small-area model, third generation since
   January 2022 estimates;
   [guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)).
   Nothing in the files marks which.
5. **Aggregation.** Published aggregates are sums of their components. On monthly rows the hierarchy adds exactly
   wherever every term is published, for U statewide and metro and for S statewide (0 differences above 0.05
   thousand), with two exceptions: California U `15` against `10` + `20` is off by 0.1 thousand in 131 months of
   1990-2024, and Puerto Rico's adjusted supersectors exceed its total in 13 months of 2001-2002 (up to 2.5 thousand;
   its S `06` against `15` + `30` is off in 21 months). Government ownership adds where every part is published
   ([clean_tables.md](clean_tables.md#5-using-the-tables)).
6. **States and the nation** are estimated independently ([state release technical note](https://www.bls.gov/news.release/laus.tn.htm)).

**What gets published** ([guaranteed publication levels](https://www.bls.gov/sae/additional-resources/guaranteed-publication-levels.htm)):
statewide units and MSAs over 100,000 jobs get the supersectors and federal, state and local government; smaller
MSAs the aggregates and total government; anything more detailed must pass a sufficiency test (at least 30 UI
accounts in the sample, or universe employment of at least 3,000 with 50% sample coverage), reviewed yearly.
Confidentiality is reviewed once a year per series, and a series that fails is modelled or removed; BLS states that
no series is currently suppressed ([HOM presentation](https://www.bls.gov/opub/hom/sae/presentation.htm)). The files
have no suppression code: a missing combination is unpublished, never 0.

## Seasonal adjustment

From the [SAE seasonal adjustment page](https://www.bls.gov/sae/seasonal-adjustment/):

- X-13ARIMA-SEATS, in two steps: benchmarked months and later sample months are adjusted separately and spliced.
- **Concurrent adjustment** since January 2018 data: factors are re-estimated every month, so an S value can change
  in a month whose U value did not.
- Statewide total private, goods-producing, service-providing and private service-providing are sums of adjusted
  components (Virgin Islands goods-producing adjusted directly), so S `00` = `05` + `90` and `05` = `06` + `08` hold on
  all 23,373 statewide months. Metro and division total nonfarm is adjusted directly, so divisions do not add to
  their MSA when adjusted.
- Adjusted series exist only for AE employment, type `26` and the diffusion indexes, from 1990 (Walla Walla 2000);
  51,468 months of paired U series have no S value. Month-to-month industry change in a metro has only unadjusted
  answers.

## Revisions

| Stage | When | What changes | Marker |
|---|---|---|---|
| Preliminary | About 5 weeks after the reference week | First estimate | `P`, on exactly the latest month of every series (the clean tables' `preliminary`) |
| Final sample-based | One month later | Revised once with late reports | none |
| Concurrent seasonal re-estimation | Every month | Recent S values | none |
| Annual benchmark | With January data, normally March | U: about 21 months replaced or re-estimated; S: five years | `benchmark_year` |
| Later | Any time | Corrections, removals, reconstructions, deletion of a series | `C` for corrections only |

- **Every release restates history in place**, so only a whole-table replace keeps one vintage, and the lake's
  history is the latest vintage: BLS keeps no database of first-published values
  ([Q&A](https://www.bls.gov/sae/questions-and-answers.htm)). Revision tables are published separately
  ([revisions](https://www.bls.gov/sae/tables/revisions/home.htm)); they are not in the lake. `dd_as_at_date` is the
  vintage; `dd_effective_date` is the nominal first-release month and never moves.
- **The benchmark** replaces sample levels with QCEW counts plus noncovered employment, through September
  ([benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)). The
  2025 benchmark (published 2026-04-08 with January 2026 data, later than the usual March) replaced unadjusted
  April 2024-September 2025, re-estimated October-December 2025 and revised adjusted data from January 2021. Mean
  absolute revision of September 2025 total nonfarm: 0.9% for states (-3.7% to 1.4%), 1.2% for MSAs (-5.8% to
  5.1%). A break in month-to-month change can appear at the seams in U series.
- **Significance and standard errors are not in the files.** The releases headline changes significant at 90%
  ([technical note](https://www.bls.gov/news.release/laus.tn.htm)); ranking by size differs: in September 2026 New
  York had the largest adjusted over-the-month gain (+19,600) though the release names only New Jersey, South
  Carolina and Wisconsin, and the metro release omits Houston and Los Angeles, the 2nd and 3rd largest unadjusted
  over-the-year gains. Standard errors: the
  [reliability page](https://www.bls.gov/sae/additional-resources/reliability-of-state-and-area-estimates.htm).

### Corrections

Announced on the [errata page](https://www.bls.gov/bls/errata/sae_errata.htm):

| Date | Action | Trace in the lake |
|---|---|---|
| 2026-04-22 | Values "incorrectly published in the BLS database on April 8, 2026" corrected: New Mexico statewide `00000000`, `07000000`, `90000000`, `90930000` and `90931611` (S and U) for June-August 2024 with their U 2024 `M13`, the New Mexico S type-26 values for June-November 2024, and three All States diffusion indexes (spans 3, 6, 12) for July 2024 | Exactly the 41 values with footnote `C`. Mixed within a cell-month (New Mexico S total nonfarm 2024 M09-M11 has `C` on type 26 but not on type 01), so the clean tables carry no flag |
| 2026-06-12 | Values removed: Washington-Arlington-Alexandria total private AE hours and earnings, January 2007-December 2010 and their annual averages; Seattle-Tacoma-Bellevue state government educational services, 1990-1991 | No trace: the series begin later (`SMU11479000500000002` 2011, `SMU53426609092161101` 1992) |

A series' begin date can therefore move forward between vintages.

### Deleted series and missing values

- `lake.raw.bls.sae.series` lists live series only: a discontinued series is deleted with its history. With January
  2026 data BLS discontinued about 900 detailed series
  ([notice](https://www.bls.gov/sae/notices/2026/notice-of-publication-changes-with-the-release-of-january-2026-data.htm)).
- Within a series no month is missing: every series runs without a gap from its first month to 2026-09, October
  2025 included (never released on its own because of the funding lapse,
  [revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm)).
- 65 rows have a null `value`: `SMU53451040000000001` (Tacoma-Lakewood total nonfarm, U), January 1982 to the 1986
  `M13`, unfootnoted (the file's `-`), with no other measure in those months. BLS does not document the gap.

## Coverage over time

| Series | Begins |
|---|---|
| Statewide U total nonfarm | 1939 for 46 units; complete for the 50 states + DC from 1960 (Alaska last), all 53 units from 1980 (VI 1975, PR 1980) |
| Metro U total nonfarm | 1949-2000 (73 metros before 1990, 357 in 1990); complete from 2000, when Walla Walla begins |
| Any other industry | 1990 at the earliest ([Q&A](https://www.bls.gov/sae/questions-and-answers.htm)): before 1990 only total nonfarm exists (126 series) |
| Seasonally adjusted | 1990 at the earliest |
| AE hours and earnings | 2007 for 888 of 966 series; 2011 for 68 metros new under the 2023 delineations; 3 in 2008, 7 in `M04` of 2013 or 2015 |
| PE series | 2001 at the earliest (latest 2011) |

Clean monthly rows per year: `state_monthly` 552 in 1939, 46,836 in 1990, 49,944 in 2025; `metro_monthly` 624 in
1980, 114,492 in 1990, 119,724 in 2025. A cross-area hours or earnings panel before 2011 is unbalanced.

## Classification and delineation vintages

All history is on one industry classification and one set of areas; each change was handled by reconstructing
history, so no break is flagged, but reconstructed history is an approximation.

| Standard | In SAE since | History |
|---|---|---|
| NAICS 2022 | January 2023 data | Affected series reconstructed, some discontinued ([NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm), [MLR](https://www.bls.gov/opub/mlr/2024/article/reconstruction-of-ces-time-series-implementing-the-naics-2022-redefinitions.htm)) |
| NAICS (from SIC) | January 2003 data | Reconstructed, most series to 1990. The SIC estimates (to 2003, from 1964) are not comparable at a detailed level ([Q&A](https://www.bls.gov/sae/questions-and-answers.htm)) |
| OMB Bulletin 23-01 | January 2025 data (2024 benchmark) | AE series of changed areas rebuilt from QCEW microdata back to 1990 or the earliest record (Lakewood-New Brunswick `29484`, created in 2023, has data from 1990); total-private hours and earnings for new areas built from 2011; earlier non-AE history ratio-adjusted. 80 MSAs changed, 27 new, 12 dropped; 11 new divisions; 10 nonstandard areas and the NECTAs dropped ([2025 benchmark article, PDF](https://www.bls.gov/sae/publications/benchmark-article/archives/annual-benchmark-article-2025.pdf), [notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm)). The reconstruction statement does not cover the pre-1990 total nonfarm of the 73 metros that begin earlier (unverified) |

An `area_code` from an upload before March 2025 can name another set of counties, or no longer exist.

Ownership reclassifications are published without a flag: from July 2014 Oregon state-government educational
services drops to 0.0 in Corvallis (11.0 thousand in June 2014) and Eugene-Springfield, while statewide Oregon state
government falls from 81.1 thousand (2013) to 55.9 (2016) and local government rises from 180.3 to 222.6. History
was not reconstructed, so these series break.

### Timeline

| When (data month) | Event | Source |
|---|---|---|
| 1939 | Statewide total nonfarm begins | [`sm.txt`](https://download.bls.gov/pub/time.series/sm/sm.txt) |
| 1990 | Most NAICS-based series begin | [Q&A](https://www.bls.gov/sae/questions-and-answers.htm) |
| Jan 2003 | SIC to NAICS | [Data access tips](https://www.bls.gov/sae/data/ces-state-and-area-data-access-tips.htm) |
| 2007 | First AE hours and earnings in the files | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| 2011 | BLS takes over production of the estimates from the states | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| Oct 2012 - Nov 2016 | Error in metro hours and earnings; about 1,000 series suppressed 2016-12-16 and republished | [2016 notice](https://www.bls.gov/sae/notices/2016/hours-and-earnings-error-suppression.htm) |
| Jan 2018 | Concurrent seasonal adjustment | [Seasonal adjustment](https://www.bls.gov/sae/seasonal-adjustment/) |
| Mar 2020 - Oct 2021 | COVID-19 outliers, temporary model changes | [HOM history](https://www.bls.gov/opub/hom/sae/history.htm) |
| Jan 2022 | Third-generation small-area model | [HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm) |
| Jan 2023 | NAICS 2022 | [NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm) |
| Jan 2025 | OMB Bulletin 23-01 delineations | [Notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm) |
| Oct 2025 | Funding lapse: October published with November in January 2026 | [Revised release dates](https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm) |
| Jan 2026 | Birth-death model change; about 900 series discontinued; 2025 benchmark (April 2026) | [Series notice](https://www.bls.gov/sae/notices/2026/notice-of-publication-changes-with-the-release-of-january-2026-data.htm) |
