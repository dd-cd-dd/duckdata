# OEWS coverage, methodology and measure definitions

What population the OEWS estimates describe, how they are produced, and exactly what each measure is. Statements are for the May 2025 estimates unless dated. Primary sources: the [technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm), the [Handbook of Methods](https://www.bls.gov/opub/hom/oews/home.htm) and the [survey methods statement (PDF)](https://www.bls.gov/oes/methods_25.pdf).

## Scope

| Dimension | In scope | Out of scope |
|---|---|---|
| Workers | Full- and part-time wage-and-salary employees, including those on paid leave and salaried officers of incorporated firms | Self-employed, owners and partners of unincorporated firms, household workers, unpaid family workers ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)) |
| Industries | All nonfarm NAICS industries; in agriculture only logging (113310), support activities for crop production (1151) and for animal production (1152) | Rest of NAICS 11; private households (814) |
| Government | State and local government; federal executive branch, U.S. Postal Service, Tennessee Valley Authority | Military; federal legislative and judicial branches |
| Occupations | 22 SOC major groups | Major group 55, Military Specific Occupations |
| Geography | 50 states, DC, Guam, Puerto Rico, U.S. Virgin Islands | Other territories |

An employee is counted at the establishment that is the permanent duty station. A worker with two occupations is reported in the one requiring the highest skill, or where most time is spent; working supervisors (20% or more of time on the supervised work) are classified with the workers they supervise ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)).

## Sample and reference period

| Item | Value | Source |
|---|---|---|
| Frame | State unemployment insurance files (the QCEW universe), about 8.8 million in-scope units; supplementary sources for rail transportation (NAICS 4821) and Guam | [technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm), [design](https://www.bls.gov/opub/hom/oews/design.htm) |
| Panels | Two per year, May and November, 186,000 to 189,000 establishments each | [technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm) |
| Pooling | Six panels over three years, about 1.1 million establishments. May 2025 = November 2022, May 2023, November 2023, May 2024, November 2024, May 2025 | same |
| Stratification | Metropolitan or nonmetropolitan area, industry, ownership, size; larger employers more likely selected; the largest are sampled with virtual certainty once every three years | same, [FAQ](https://www.bls.gov/oes/oes_ques.htm) |
| Censuses | Federal executive branch, USPS, TVA and state government (excluding state schools and hospitals) are taken as an annual census | [technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm), [design](https://www.bls.gov/opub/hom/oews/design.htm) |
| Size | Unweighted sampled employment 84.7 million, about 55% of national employment | same |
| Response | 66.2% of establishments, 67.2% of weighted sampled employment (50 states and DC) | same |

Each year the two oldest panels drop out and two enter, so consecutive releases share four of six panels.

## Estimation (MB3)

Since the May 2021 estimates OEWS uses a model-based method called MB3 ([calculation](https://www.bls.gov/opub/hom/oews/calculation.htm)):

1. **Population employment.** Each establishment's employment is set to the average of its QCEW employment for the reference May and the preceding November (May 2025 and November 2024).
2. **Observed units** are respondents whose reported industry, ownership and area match QCEW and whose reported employment is within 50% or 5 jobs of population employment. They are represented by their own data.
3. **Unobserved units** (not sampled, nonrespondents, unstable respondents) get predicted staffing patterns and wages from a donor pool of typically 10 nearest-neighbour respondents, as few as 5. Donors are matched on detailed industry, area, ownership, size and panel age, and closer donors get more weight.
4. **Wage adjustment.** Wages from earlier panels are adjusted to the reference date, and donor wages are adjusted for differences in area and industry, with factors from a regression on the OEWS data. A predicted wage below the applicable state or federal minimum wage is raised to it.
5. **Benchmark factors** to QCEW employment are used for model fitting only, not applied to the estimates.
6. **Estimates** are computed over the whole population of reported and predicted units.

Estimates for May 2020 and earlier used a design-based method with wages updated by the Employment Cost Index ([FAQ](https://www.bls.gov/oes/oes_ques.htm)).

## Measure definitions

Column names are those of the clean tables; the datatype code is the raw `datatype_code`.

| Code | Column | Definition |
|---|---|---|
| 01 | `employment` | Sum of employment in the occupation over the estimation cell (area x occupation, or industry x occupation). Jobs, not persons: a person with two jobs is counted twice |
| 03 | `hourly_mean_wage` | `sum(wage x employment) / sum(employment)`: "computed by dividing summed wages by total employment for an estimation cell" ([calculation](https://www.bls.gov/opub/hom/oews/calculation.htm)) |
| 06-10 | `hourly_p10_wage` ... `hourly_p90_wage` | Percentiles "computed directly from the predicted population using the empirical distribution function with averaging". `p25 = $15.00` means 25% of jobs in the occupation pay less than $15.00 |
| 04, 11-15 | `annual_*_wage` | Corresponding hourly estimate x 2,080 hours (52 x 40). Where no hourly wage is published the annual wage comes directly from reported annual pay ([footnote 2](https://download.bls.gov/pub/time.series/oe/oe.footnote)) |
| 02 | `employment_rse_pct` | `100 x SE(employment) / employment` |
| 05 | `mean_wage_rse_pct` | `100 x SE(mean wage) / mean wage`. One value serves the hourly and the annual mean |
| 16 | `employment_per_1000_jobs` | `1000 x E(area, occupation) / E(area, all occupations)` ([about the estimates](https://www.bls.gov/oes/current/oes_abo.htm)) |
| 17 | `location_quotient` | `[E(area, occ) / E(area, all)] / [E(US, occ) / E(US, all)]` ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). An occupation with 10% of area employment and 2% of U.S. employment has a quotient of 5 |

Notes on the definitions:

- **Wage concept.** Straight-time gross pay excluding premium pay. Included: base rate, cost-of-living allowances, guaranteed pay, hazardous-duty pay, incentive pay including commissions and production bonuses, tips. Excluded: back pay, jury duty pay, overtime, severance, shift differentials, nonproduction bonuses, employer cost of supplementary benefits, tuition reimbursements ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)). It is a rate of pay, not earnings: hours worked are not collected.
- **Annual wages** "may not represent annual pay should the workers work more or fewer than 2,080 hours per year" ([calculation](https://www.bls.gov/opub/hom/oews/calculation.htm)). Part-time workers are reported at their hourly rate, so an annual figure for a largely part-time occupation overstates typical annual earnings.
- **Annual-only and hourly-only occupations.** Occupations typically paid annually without working 2,080 hours (teachers, pilots, flight attendants) have annual wages only; occupations paid hourly without year-round full-time schedules (actors, musicians and singers) have hourly wages only. In the lake the missing unit is null with footnote 4.
- **Wage data types.** Most wage data are exact rates. A small share of records is still collected in 12 wage intervals, the top one open-ended at $115.00 per hour ($239,200 per year) for the November 2022 to May 2025 panels ([concepts, table 1](https://www.bls.gov/opub/hom/oews/concepts.htm)). This interval is the origin of the top-code footnote; see [suppression_and_top_coding.md](suppression_and_top_coding.md).
- **Per-1,000 and location quotient** exist for states, metros and nonmetros only (in the lake: 36,090 state, 147,084 metro and 47,511 nonmetro values for May 2025), never for the nation. BLS evidently computes them from unrounded employment: recomputing from the published `employment` reproduces them within the rounding of the numerator in all but 104 of 230,685 cells, but relative differences reach 32% where employment is a few tens of jobs (observed in the lake; BLS does not document this).

## Precision and rounding

| Measure | Published precision | Source |
|---|---|---|
| Employment | Nearest 10 jobs | [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt) |
| Hourly wages | Cents | same |
| Annual wages | `oe.txt` says nearest dollar. Every May 2025 `annual_mean_wage` in the lake is a multiple of $10, and differs from published hourly x 2,080 by up to about $15, so annual values are derived from unrounded hourly values | Observed; the $10 rounding is not documented by BLS (unverified) |
| RSE | 0.1 percentage point | [`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt) |
| Employment per 1,000 jobs | 3 decimals | Observed |
| Location quotient | 2 decimals | Observed |

## Reliability

- The standard error is the "MB3 model error", from 300 bootstrap replicates, each repeating model fitting and population prediction on a resample: `var = sum_b (theta_b - theta)^2 / (300 - 1)` ([calculation](https://www.bls.gov/opub/hom/oews/calculation.htm), [methods](https://www.bls.gov/oes/methods_25.pdf)).
- Intervals: 68% = +/- 1.0 SE, 90% = +/- 1.6 SE, 95% = +/- 2.0 SE. Example from BLS: employment 5,000 with RSE 2.0% has SE 100 and a 90% interval of 4,840 to 5,160 ([presentation](https://www.bls.gov/opub/hom/oews/presentation.htm)).
- Standard errors "are not intended to measure other types of nonmodel error, including any biases in the data" (same page). A small RSE on a cell that is mostly predicted from donors is not evidence of accuracy.
- No RSE is published for percentile wages, per-1,000 or location quotients.
- Estimates are screened before release; failing cells are withheld (see [suppression_and_top_coding.md](suppression_and_top_coding.md)). The criteria are not public.

## Release-specific notes

- May 2025 was released on 2026-05-15, later than the usual March or April, because of the lapse in appropriations from 2025-10-01 to 2025-11-12; BLS reports a normal response rate and no change of method ([technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)).
- State x industry and state x ownership estimates are published separately "for research purposes only", with fewer quality checks, for states only and for detailed occupations and major groups only ([research estimates](https://www.bls.gov/oes/oessrcres.htm)). They are not in the lake.
- BLS cautions against using OEWS to compare public and private pay: annual wages assume 2,080 hours, and differences in work level, experience, establishment size and location are not controlled ([notice](https://www.bls.gov/oes/notices/2010/comparing-occupational-wages-across-ownership-groups.htm), not re-fetched for this document).
