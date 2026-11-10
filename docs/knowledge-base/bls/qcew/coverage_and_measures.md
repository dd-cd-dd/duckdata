# QCEW coverage, concepts and measure definitions

What is counted, how it is collected and how every published measure is computed. Field-level notes are in the [data dictionary](qcew_data_dictionary.md). External facts were checked against the linked BLS pages on 2026-11-09 unless marked otherwise.

## Source and nature of the data

- QCEW (called ES-202 until 1998, then Covered Employment and Wages, QCEW since 2002) is a tabulation of administrative records, not a sample survey ([history](https://www.bls.gov/opub/hom/cew/history.htm)).
- Inputs: the Quarterly Contributions Reports that employers file with state unemployment-insurance (UI) agencies, and reports from federal agencies under Unemployment Compensation for Federal Employees (UCFE). Two BLS collections maintain the classification: the Annual Refiling Survey (verifies industry and location for roughly a third of businesses each year) and the Multiple Worksite Report (splits multi-establishment employers by worksite) ([data sources](https://www.bls.gov/opub/hom/cew/data.htm), [overview](https://www.bls.gov/cew/overview.htm)).
- Being a census, the data have no sampling error, only non-sampling error ([design](https://www.bls.gov/opub/hom/cew/design.htm)). They are not wholly "reported" either: see [Imputation](#imputation-and-proration).
- QCEW is not seasonally adjusted in any file.

## Coverage

| Aspect | Value |
|---|---|
| Universe | Jobs covered by state UI laws or UCFE: private employers, state and local government, federal civilian |
| Share of U.S. jobs | More than 95% ([overview](https://www.bls.gov/cew/overview.htm)). 2025 annual average: 155.7 million jobs and 12.1 million establishments ([annual averages](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/current/)) |
| Entities | 50 states, District of Columbia, Puerto Rico, U.S. Virgin Islands (53). National totals exclude Puerto Rico and the Virgin Islands |
| Excluded workers | Proprietors, the unincorporated self-employed, unpaid family members, some farm and domestic workers, railroad workers (covered by the railroad UI system), members of the armed forces, most elected officials, employees of certain national-security agencies, and workers who earned no wages in the whole pay period because of stoppages, layoff or unpaid leave ([overview](https://www.bls.gov/cew/overview.htm), [concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)) |
| Agriculture | Partial: "about 44 percent of the workers in agriculture" are covered ([design](https://www.bls.gov/opub/hom/cew/design.htm)) |
| State variation | UI coverage rules are set by state law, so marginal categories (small farms, domestic workers, nonprofits, students) differ by state ([data sources](https://www.bls.gov/opub/hom/cew/data.htm)) |

## Concepts

| Concept | Definition |
|---|---|
| Establishment | A single economic unit, usually at one physical location, engaged in one predominant activity. Not a firm: a company with ten stores is ten establishments. The industry is that of the predominant activity ([concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)) |
| Establishment count | "The number of establishments whose activities were reported to the Unemployment Insurance system for the quarter" ([definitions](https://www.bls.gov/help/def/ew.htm)). Changes in how a multi-unit employer reports (one consolidated account versus per worksite) move the count without any real change |
| Employment | "The number of covered workers who worked during, or received pay for, the pay period which included the 12th day of the month" ([definitions](https://www.bls.gov/help/def/ew.htm)). Filled jobs, full- and part-time, permanent and temporary, counted at the place of work. A person with two covered jobs is counted twice. Workers on paid leave are included |
| Total wages | "The wages paid by Unemployment Insurance covered employers during the calendar quarter, regardless of when the services were performed" ([definitions](https://www.bls.gov/help/def/ew.htm)). Under most state laws this includes bonuses, stock options, severance pay, profit distributions, the cash value of meals and lodging, tips and other gratuities, and in some states employer contributions to deferred-compensation plans such as 401(k). Employer contributions to social security, health insurance, UI, workers' compensation and private pensions are excluded; employee contributions to the same and tax withholding are included ([overview](https://www.bls.gov/cew/overview.htm), [concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)) |
| Taxable wages | The part of total wages subject to state UI tax, as reported by the state. Each state sets its own taxable wage base (the federal base is the first $7,000 per worker per year), so levels are not comparable across states and fall through the year as workers pass the base (the cross-state point is the project's inference; unverified on BLS pages) |
| Contributions | UI taxes employers paid for the quarter. Depends on state tax schedules and each employer's experience rating. Federal agencies and other reimbursing employers pay no contributions: both taxable wages and contributions are 0 on every disclosed `own_code` 1 row of 2024-2025, and on 94% of state and 52% of local government rows (measured 2026-11-10) |

Units: all wage, taxable-wage and contribution columns are whole U.S. dollars, nominal. Employment is a count of jobs. Establishments is a count.

## Reference periods

| Measure | Reference |
|---|---|
| `month1_emplvl`, `month2_emplvl`, `month3_emplvl` | Pay period including the 12th of the first, second and third month of the quarter (Q1: January, February, March) |
| `qtrly_estabs` | The quarter |
| `total_qtrly_wages`, `taxable_qtrly_wages`, `qtrly_contributions` | Paid during the calendar quarter |
| Annual columns | The calendar year |

## Derived measures

All formulas below are BLS definitions. Published values are whole dollars (wages) and tenths (percent changes, per BLS); location quotients carry two decimals in the files (observed; BLS does not state the rounding).

### Quarterly

```
avg_wkly_wage = total_qtrly_wages / ((month1_emplvl + month2_emplvl + month3_emplvl) / 3) / 13
```

Computed by BLS on unrounded inputs ([definitions](https://www.bls.gov/help/def/ew.htm)). The divisor is always 13 weeks regardless of the calendar. Measured on 2024-2025: rounding the formula applied to the published columns reproduces `avg_wkly_wage` on every disclosed row with employment (11.5 million), and when the three months sum to 0 the column is 0 even if wages were paid.

### Annual

```
annual_avg_estabs    = mean of the 4 quarterly establishment counts
annual_avg_emplvl    = mean of the 12 monthly employment levels
total_annual_wages   = sum of the 4 quarterly total wages   (same for taxable_annual_wages, annual_contributions)
annual_avg_wkly_wage = total_annual_wages / annual_avg_emplvl / 52
avg_annual_pay       = total_annual_wages / annual_avg_emplvl
```

Sources: [definitions](https://www.bls.gov/help/def/ew.htm), [annual layout](https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm).

- `avg_annual_pay` is pay per job, not per worker and not a full-time-equivalent salary.
- Measured on 2024-2025 by rebuilding from `qcew_qtrly_singlefile`: `annual_avg_emplvl` is the 12-month sum divided by 12 and `annual_avg_estabs` the 4-quarter sum divided by 4, both with ties rounded to even, exact on every row; quarters in which the cell did not exist (`-`) count as zeros, so a cell that existed for one quarter has a quarter of its level. The wage sums are exact. `avg_annual_pay` and `annual_avg_wkly_wage` use the unrounded average employment: they match the rebuilt quotient (within 1) but not the quotient of the published columns, and can be non-zero where `annual_avg_emplvl` is 0.
- Use the annual table for annual figures. Rebuilding them from `qcew_qtrly_singlefile` fails wherever any quarter of the cell is suppressed or absent, since suppressed quarters are zero-filled; the annual cell has its own disclosure decision. BLS also notes that averaging annual averages of components differs from its own method of aggregating the monthly or quarterly components first ([Q&A 9](https://www.bls.gov/cew/questions-and-answers.htm)).

### Location quotients (`lq_*`)

```
lq = (cell value / all-industry, all-ownership total of the same area)
   / (U.S. value of the same industry and ownership / U.S. all-industry, all-ownership total)
```

- "The reference industry is always the all-industry, all-ownerships total for the local area" and "the U.S. is used as the reference area for all LQs within the files" ([location quotients explained](https://www.bls.gov/cew/about-data/location-quotients-explained.htm)). The base cannot be changed; an LQ against a state or another base must be recomputed from levels.
- 1 means the industry has the same share locally as nationally. For `US000` rows the LQ is 1 by construction.
- BLS documents the formula with employment and states that "the calculation process is the same for the other data points". For the additive measures (establishments, wages, taxable wages, contributions) the formula applies directly. For the ratio measures (`lq_avg_wkly_wage`, `lq_annual_avg_wkly_wage`, `lq_avg_annual_pay`) BLS does not state the computation. Measured on 2025 Q4, `lq_avg_wkly_wage` is the same ratio of ratios with the weekly wage in place of the level: (cell AWW / area all-industry, all-ownership AWW) / (U.S. AWW of the industry and ownership / U.S. all-industry, all-ownership AWW). It is not the cell's wage relative to the U.S. wage of the same industry. The annual ratio LQs were not recomputed (unverified).
- Measured on 2025 Q4, the documented formula reproduces `lq_month3_emplvl`, `lq_total_qtrly_wages` and `lq_qtrly_estabs` to the published two decimals on more than 99.99% of unflagged rows.
- When any component is unavailable (the cell or its U.S. reference cell is suppressed), the LQ is set to 0 and `lq_disclosure_code` is `N` ([Q&A 13](https://www.bls.gov/cew/questions-and-answers.htm)). An `lq_*` of 0 with the flag set is missing, not "no concentration". The establishment LQ is the exception: it stays published on flagged rows.

### Over-the-year changes (`oty_*`)

```
oty_<m>_chg     = value(year, qtr) - value(year - 1, qtr)
oty_<m>_pct_chg = 100 * (value(year, qtr) - value(year - 1, qtr)) / value(year - 1, qtr)
```

- Same cell, same quarter (or annual value), one year earlier. "Each OTY field was calculated using the rounded values present in the file"; the average-weekly-wage change is the difference of the two published averages, not a recomputation ([over-the-year calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm)).
- The prior-year value is the one current when the file was built. Because prior-year files are revised in place, an `oty_*` value in the lake may not equal the difference of the two level values now in the lake if the two partitions were fetched at different vintages.
- These are unadjusted comparisons: reclassifications, NAICS revisions, geography changes and employer reporting changes are all in the difference. The County Employment and Wages news release uses a different, adjusted prior-year base that removes administrative (noneconomic) changes, valid only for that release's comparison, so release figures can differ materially from `oty_*` ([technical note](https://www.bls.gov/cew/news-release-technical-note.htm), [calculation](https://www.bls.gov/opub/hom/cew/calculation.htm)).
- When a component is unavailable the values are 0 and `oty_disclosure_code` is `N`, except the establishment change and percent change, which stay published.
- Measured on 2025 against 2024: `oty_*_chg` equals the difference of the two published values on all 5.2 million rows disclosed in both years. A percent change from a prior value of 0 is written as `100.0` (or `0.0` when the current value is also 0), so `100.0` is ambiguous.

## Reading the average weekly wage

`avg_wkly_wage` is total pay divided by jobs, not a wage rate ([fact sheet](https://www.bls.gov/cew/publications/factsheets/fluctuations-in-average-weekly-wages.htm)):

- It includes irregular pay (bonuses, stock options, severance), so quarters with bonus payouts, typically Q1 and Q4 in finance and management, spike.
- Wages are counted when paid. A quarter can contain six or seven biweekly paydays for the same employer, which alone moves the average several percent.
- It mixes full-time and part-time jobs and has no hours information. Shifts in the part-time share or in the high/low-wage industry mix change it without any pay change.
- Numerator and denominator have different reference periods: wages for the whole quarter, employment for three pay periods.

## Imputation and proration

- Missing or delinquent employer reports are imputed by the states. Reported shares for 2024 Q1 to 2026 Q1 were about 89-92% of establishments and 96-97% of employment and wages ([reporting rates](https://www.bls.gov/cew/reporting-rates/), as read by the project). Imputed and reported values are not distinguished in the files.
- Method change: until 2020 a non-respondent's employment was carried forward from its own prior month, scaled by its year-earlier over-the-month change. Starting with the second publication of 2020 Q1 and all of 2020 Q2 onward, the prior month is scaled by the current-to-prior ratio of reporting establishments in the same cell, and UI-claims information is used to identify businesses that have closed. Earlier data were not revised ([imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm)).
- When a multi-establishment employer reports only a total, it is prorated across its establishments ([calculation](https://www.bls.gov/opub/hom/cew/calculation.htm)).
- Unclassifiable establishments are kept in the totals under `industry_code` 999999 and area `SS999`.

## References

| Document | What it covers |
|---|---|
| [QCEW overview](https://www.bls.gov/cew/overview.htm) | Coverage, exclusions, sources, definitions |
| [Handbook of Methods: concepts](https://www.bls.gov/opub/hom/cew/concepts.htm) | Employment, wages, establishment; comparison with other programs |
| [Handbook of Methods: data sources](https://www.bls.gov/opub/hom/cew/data.htm) | QCR, UCFE, Annual Refiling Survey, Multiple Worksite Report |
| [Handbook of Methods: design](https://www.bls.gov/opub/hom/cew/design.htm) | Universe, census nature, reference periods |
| [Handbook of Methods: calculation](https://www.bls.gov/opub/hom/cew/calculation.htm) | Aggregation, imputation, proration, adjusted over-the-year base |
| [QCEW field definitions](https://www.bls.gov/help/def/ew.htm) | Verbatim definitions and the weekly-wage and annual-pay formulas |
| [Location quotients explained](https://www.bls.gov/cew/about-data/location-quotients-explained.htm) | LQ formula and reference base |
| [Over-the-year calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm) | OTY formulas and rounding |
| [Fluctuations in average weekly wages](https://www.bls.gov/cew/publications/factsheets/fluctuations-in-average-weekly-wages.htm) | Why the average weekly wage moves |
| [Imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm) | Old and new imputation methods, 2020 change |
| [Reporting rates](https://www.bls.gov/cew/reporting-rates/) | Share reported versus imputed |
| [County Employment and Wages technical note](https://www.bls.gov/cew/news-release-technical-note.htm) | Adjusted over-the-year comparisons in the news release |
