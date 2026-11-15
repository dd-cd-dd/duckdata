# QCEW methodology and comparability

What QCEW counts, how BLS computes and withholds each measure, and what changes between years and vintages.
[Name] cites the [References](#references); figures marked "measured" are in
[measured_file_facts.md](measured_file_facts.md), with the files they were measured on.

## Source and coverage

- A tabulation of administrative records, not a sample: employers' Quarterly Contributions Reports to the
  state unemployment-insurance (UI) agencies, and federal agencies' reports under UCFE [data sources]. A census,
  "only subject to non-sampling errors" [design]: no standard errors, weights or estimate types. Called ES-202
  until 1998 [history].
- **Universe**: jobs covered by state UI laws or UCFE, "about 95 percent of all wage and salary civilian
  employment" [Q&A]. Excluded: proprietors, the unincorporated self-employed, unpaid family members, certain farm
  and domestic workers, railroad workers (railroad UI system), the armed forces, most elected officials [overview];
  agriculture is about 44% covered [design]. UI coverage is state law, so marginal categories differ by state.
- **Geography**: the U.S., 50 states, DC, Puerto Rico, the Virgin Islands, every county or equivalent, MSAs,
  MicroSAs and CSAs. National totals exclude PR and VI [agglvl titles].
- **Imputation, unmarked.** Missing reports are imputed and nothing in the files says which. Reported shares:
  2025 Q1 91.2% of establishments, 96.5% of March employment, 95.6% of wages; 2026 Q1 (preliminary) 89.4%,
  96.0%, 96.2% [reporting rates]. The method changed with the second publication of 2020 Q1; "Data prior to
  2020 were not revised" [imputation]. A multi-unit employer reporting only a total is prorated over its
  establishments [calculation]. Unclassifiable establishments stay in the totals as industry `999999` and area
  `SS999`.

## Concepts

| Concept | Definition |
|---|---|
| Establishment | A single economic unit, usually one location, with one predominant activity; not a firm ("a firm ... may consist of one or more establishments" [Q&A]). No firm count or employer id is published. A multi-unit employer changing how it reports moves the count with no real change |
| Employment | Covered workers "who worked during, or received pay for, the pay period which included the 12th day of the month" [definitions]: filled jobs, full- and part-time, at the place of work. "A multi-job holder will be counted two or more times" [Q&A]. `month1`-`month3` are the quarter's months (Q1: January-March) |
| Total wages | "Paid by Unemployment Insurance covered employers during the calendar quarter, regardless of when the services were performed" [definitions]: bonuses, stock options, severance, tips, in some states employer 401(k) contributions; not employer social-insurance or pension contributions [concepts]. Whole nominal dollars |
| Taxable wages, contributions | State UI tax quantities: each state sets its own wage base and schedule, so neither is comparable across states (inference, unverified on a BLS page). 0 for federal and other reimbursing employers (measured) |

## Derived measures

BLS's formulas [definitions], and how the files round them (measured):

| Measure | Formula | As published |
|---|---|---|
| `avg_wkly_wage` | `total_qtrly_wages / mean(month1..3) / 13` | Whole dollars, half up; **0 when the three months sum to 0**, even with wages paid |
| `annual_avg_estabs`, `annual_avg_emplvl` | Mean of the 4 quarterly counts, of the 12 months | Ties to even; the divisor is 4 or 12 even for a cell that existed part of the year; can round to 0 |
| Annual wages, taxable wages, contributions | Sum of the 4 quarters | Exact |
| `avg_annual_pay`, `annual_avg_wkly_wage` | Annual wages / average employment (/ 52) | On the **unrounded** average: not reproducible from the published columns, and non-zero on rows whose `annual_avg_emplvl` is 0 |
| `lq_<m>` | `(cell / area all-industry all-ownership total) / (U.S. same industry and ownership / U.S. total)` [LQ]; the U.S. is always the base | 2 decimals |
| `oty_<m>_chg`, `_pct_chg` | Current minus the same cell a year earlier, from the rounded published values [OTY] | Percent to tenths; `100.0` from a prior of 0, `0.0` when both are 0; a prior `-` counts as 0 |

- **Average weekly wage is not a wage rate.** It moves with bonuses (Q1 and Q4 in finance), the number of paydays
  in the quarter, and the full-/part-time mix; wages cover the quarter, employment three pay periods [AWW].
  Re-aggregate as `sum(wages) / sum(employment)`, never as a mean of averages.
- **`oty_*` is unadjusted and is not the news release's.** The County Employment and Wages release uses an
  adjusted prior-year base that removes administrative changes [technical note]: the Q1 2026 release ranks
  Licking County, OH +3.6% where the file says +5.5% [release]. The prior value is the one current when BLS
  built the file.
- **Use the annual file for annual figures.** Annual cells have their own disclosure decisions, stricter than
  the quarters', and annual pay uses unrounded means; four summed quarters mix published and zero-filled cells.

## Disclosure and suppression

`disclosure_code` is null (published), `N` (withheld) or `-` (no cell). BLS never writes a blank measure: a
withheld or absent cell is a row of zeros with the flag [Q&A 13].

| Data years | `N` | `-` | Observed (measured) |
|---|---|---|---|
| 2004 on | Establishment count published, every other measure 0 | The cell does not exist that quarter | All quarterly `N` rows have a count; `-` rows are all 0 and fill each year's rectangle |
| 2001-2003 | Every measure 0, establishments too | Same | Every `N` row of those files has 0 establishments |
| 1990-2000 | "Most suppressed cells were not included" | No cell, or suppressed | No `N` rows; an absent cell is "no cell or suppressed" |

- Withholding protects employer identity; the rules are not published, and complementary suppression withholds
  safe cells that would reveal a sibling by subtraction [Q&A 13], [calculation]. About "60 percent of the most
  detailed level data are suppressed" [Q&A 6]; measured shares rise from 2.5% of county `ownership_total` rows to
  67.5% at county NAICS6.
- "Published totals of higher-level aggregations, when disclosed, include the suppressed lower-level data"
  [Q&A 9]: a sum of published children is at most the parent. Take a total from its row.
- Building an area BLS does not publish from counties (an MSA's industries after 2025 Q2) works only if every
  county cell is published [aggregation].
- `lq_disclosure_code` / `oty_disclosure_code` are `N` when any input is unavailable (the cell, its U.S. base or
  its prior-year cell), with the governed values 0; the establishment LQ and OTY stay published ("Establishment
  count LQs and OTYCHs will still be available" [Q&A]).
- **State and local government since 2022.** From the 2022-12-06 release (2022 Q1 data) government cells a state
  designates public are no longer withheld: about 4.2 million jobs became visible in detail, totals unchanged
  [government data]. Published county own-2 annual rows went from 22,980 (2021) to 96,070 (2022), measured: a
  disclosure change, not growth.

## Comparability over time

"QCEW data are not designed as a time series" [Q&A 17]: each year is tabulated on the classifications and
geography current for it, and history is not recoded.

| Data years | Industry basis [Q&A 21] | MSA and CSA delineation [area guide] |
|---|---|---|
| 1990-2000 | NAICS 2002, reconstructed from SIC-coded data | December 2003 (applied back) |
| 2001-2006 | NAICS 2002 (2001 the first NAICS publication [history]) | December 2003 |
| 2007-2010 | NAICS 2007 | December 2003 |
| 2011-2012 | NAICS 2012 | December 2003 |
| 2013-2016 | NAICS 2012 | February 2013 |
| 2017-2021 | NAICS 2017 | February 2013 |
| 2022-2023 | NAICS 2022 | February 2013 |
| 2024 on | NAICS 2022 | July 2023 ([OMB 23-01](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf)) |

- **Industry.** Detailed codes break at each NAICS switch (split, merged, renumbered); the BLS rollups and the
  sectors are the most stable. Reclassifications from the Annual Refiling Survey take effect in Q1: "between
  fourth and first quarter, QCEW incorporates many changes in the basis of reporting" [Q&A 11], so Q1 changes in
  detail mix real and administrative change. No concordance is in the lake (BLS:
  [NAICS hierarchy crosswalk](https://www.bls.gov/cew/classifications/industry/qcew-naics-hierarchy-crosswalk.htm)).
- **Ownership.** Oregon public universities moved from state to local government in 2016 Q1 [Q&A 12];
  international government (`own_code` 4) is in private from 1995 [ownership titles].
- **Areas.** A `Cxxxx` code can cover different counties across 2012/2013 and 2023/2024, and both breaks are
  measured (369 MSAs to 2012, 388 in 2013-2023, 393 from 2024; [facts](measured_file_facts.md#7-older-files)).
  Connecticut's nine planning regions `09110`-`09190` replace its counties from 2024 Q1 with no one-to-one
  mapping [Connecticut]. Other county recodes: Shannon SD `46113` -> Oglala Lakota `46102` and Wade Hampton AK `02270` -> Kusilvak `02158` (2015 Q3 [release notes]); Bedford city VA
  `51515` into `51019` (2013), Valdez-Cordova AK `02261` -> `02063` + `02066` (2019) per [Census county changes]
  (when QCEW adopted these two: unverified). A consistent metro series is built from counties with one vintage of
  the [county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm).
- **MSA industry detail ends with 2025 Q2.** Q&A 22 and the [notice] say "beginning in the 3rd quarter of 2025",
  and the files agree (measured); the [area guide] and [overview] say the 2nd quarter. MSA-by-industry figures
  are in CES State and Metro Area, or aggregated from counties.
- **Method.** Worksite-based collection from 1989-1991 [history]; the 2020 imputation change; a 2020 Q2-Q4
  imputed-employment error corrected 2021-09-01 [imputation]; state-specific anomalies are logged in the
  [release notes] (South Carolina 2018 Q1-Q3, Colorado industry data suspended 2024-11-20 to 2025-02-19).
- **No seasonal adjustment** anywhere: compare a quarter with the same quarter of another year.

## Revisions

- Q1 is published five times, Q2 four, Q3 three, Q4 twice; every quarter and the annual average are "finalized
  with the publication of the following year's first quarter of data" [revisions], [Q&A 7]. So a year is final
  once a quarterly file of a later year exists: 2026 Q1 is preliminary and 2025 (quarters and annual) final as
  of the 2026-08-28 release, and the lake's `US000` rows equal the [revisions CSV]'s "Final Value" for 2025 Q1-Q4
  and "Initial Value" for 2026 Q1 (measured).
- The single files carry no status. The clean tables' `preliminary` derives it from which files raw holds
  ([clean_tables.md](clean_tables.md#1-decisions)); `dd_as_at_date` is the same for both current quarterly files.
- Establishment counts are revised down more than the revisions page's "rarely change more than +/- 1%": `US000`
  initial -> final 2025 Q1-Q4 -2.3%, -1.7%, -1.6%, -1.1% (2024 Q1 -2.1%); March 2025 employment +0.11%, Q1 2025
  wages +0.3% [revisions CSV]. So the 2026 Q1 file's over-the-year establishment change (+3.5%) compares a
  preliminary count with a final one.
- BLS replaces a yearly file whole at each release ([release calendar]); the lake keeps only the latest vintage.
  News-release tables print first-published values that are never revised.

## References

| Name | Document |
|---|---|
| overview | [QCEW overview](https://www.bls.gov/cew/overview.htm) |
| Q&A | [QCEW questions and answers](https://www.bls.gov/cew/questions-and-answers.htm) (numbered answers cited as Q&A n) |
| definitions | [QCEW field definitions](https://www.bls.gov/help/def/ew.htm) |
| concepts, data sources, design, calculation, history | Handbook of Methods: [concepts](https://www.bls.gov/opub/hom/cew/concepts.htm), [data](https://www.bls.gov/opub/hom/cew/data.htm), [design](https://www.bls.gov/opub/hom/cew/design.htm), [calculation](https://www.bls.gov/opub/hom/cew/calculation.htm), [history](https://www.bls.gov/opub/hom/cew/history.htm) |
| LQ, OTY | [Location quotients explained](https://www.bls.gov/cew/about-data/location-quotients-explained.htm), [over-the-year calculations](https://www.bls.gov/cew/about-data/over-the-year-calculations.htm) |
| AWW | [Fluctuations in average weekly wages](https://www.bls.gov/cew/publications/factsheets/fluctuations-in-average-weekly-wages.htm) |
| technical note, release | [County Employment and Wages technical note](https://www.bls.gov/cew/news-release-technical-note.htm), [Q1 2026 release](https://www.bls.gov/news.release/cewqtr.nr0.htm) |
| reporting rates, imputation | [Reporting rates](https://www.bls.gov/cew/reporting-rates/), [imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm) |
| agglvl titles, ownership titles | [Aggregation level titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm), [ownership titles](https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm) |
| aggregation | [Aggregating MSA, MicroSA and CSA data from county data](https://www.bls.gov/cew/publications/factsheets/aggregating-msa-microsa-and-csa-data-from-county-data.htm) |
| government data | [Improved usability of state and local government data](https://www.bls.gov/cew/additional-resources/improved-usability-of-state-and-local-government-data.htm) |
| area guide, Connecticut, notice | [Area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm), [new 2024 Connecticut counties](https://www.bls.gov/cew/classifications/areas/new-2024-connecticut-counties.htm), [MSA presentation change](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm) |
| release notes | [News release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm) |
| Census county changes | [County changes 2010-2019](https://www.census.gov/programs-surveys/geography/technical-documentation/county-changes/2010.html) |
| revisions, revisions CSV, release calendar | [Revisions](https://www.bls.gov/cew/revisions/), [CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv), [release calendar](https://www.bls.gov/cew/release-calendar.htm) |
