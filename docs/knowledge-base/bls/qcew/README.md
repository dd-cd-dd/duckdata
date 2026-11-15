# QCEW: Quarterly Census of Employment and Wages

Establishments, monthly employment and quarterly wages of the jobs covered by unemployment insurance, by area,
ownership and industry, from BLS with the state workforce agencies. How the files are fetched is in the
[sourcing file](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md).

| Aspect | Value |
|---|---|
| Unit | One aggregate cell: area x ownership x industry, per quarter or per year. No establishment or employer records |
| Nature | A census of employers' UI tax reports: no sampling error, no standard errors; late reports imputed without a marker |
| Measures | Establishments; employment in each month; total wages, UI-taxable wages, UI contributions; average weekly wage. Annual: average establishments and employment, the sums, average annual pay. The raw files add a location quotient and an over-the-year change for every measure |
| Universe | About 95% of wage and salary civilian jobs; no proprietors, self-employed, railroad workers, armed forces; agriculture about 44% ([overview](https://www.bls.gov/cew/overview.htm)) |
| Raw tables | `lake.raw.bls.qcew.qtrly_singlefile` and `annual_singlefile` (one per yearly NAICS file fetched, 1990 on, partitioned by `filename`) and the five `*_titles` tables |
| Geography | U.S. (without PR and VI), states, DC, PR, VI, counties, MSAs, MicroSAs, CSAs. No metropolitan divisions |
| Frequency | Quarterly, about five months after the quarter; each year revised until the next year's Q1 release |

The clean tables are one per geography and grain: `lake.data.bls.qcew.national_quarterly`, `state_quarterly`,
`county_quarterly`, `msa_quarterly`, `microsa_quarterly`, `csa_quarterly` and the six `*_annual` tables, built
one period of each yearly file at a time: [clean_tables.md](clean_tables.md).

## Quirks

1. **A zero is often a placeholder.** A withheld cell is a row with `disclosure_code` `N` and every measure but
   its establishment count written `0` (57% of 2026 Q1 rows); a cell that does not exist that quarter is a `-` row
   of zeros; before 2004 a withheld cell's establishments are 0 too, and before 2001 most withheld cells are
   simply absent: [suppression](methodology_and_comparability.md#disclosure-and-suppression).
2. **Nothing sums.** Every aggregation level and the rollup ownerships `0`, `8`, `9` are rows of the same table:
   summing a quarter's rows gives 31 times the nation. Totals include suppressed cells, so published children
   fall short of their parent. Read a total from its row.
3. **`agglvl_code` is the only reliable level.** `C` codes are both MSAs and MicroSAs, and `industry_code`
   length does not give the level (`10` is the total, `11` a sector): [identifiers](identifiers_and_crosswalks.md).
4. **Government is an ownership** (`own_code` 1, 2, 3; total `8`), not industry `92`, which is public
   administration only.
5. **National totals exclude Puerto Rico and the Virgin Islands**, which have state, county and metro rows.
   `SS999` "unknown" county rows are real jobs (3.8% of county employment) that belong to no county.
6. **Not a time series.** NAICS versions and metro delineations change between years and history is not
   recoded; Connecticut's counties become planning regions in 2024; MSA industry detail ends with 2025 Q2;
   government detail opens up in 2022: [comparability](methodology_and_comparability.md#comparability-over-time).
7. **Recent data are preliminary and unmarked in raw.** The latest year is revised until the next Q1 release,
   and establishment counts fall by 1-2% on revision. The clean tables carry `preliminary`.
8. **Annual is not four quarters.** Annual cells have their own, stricter disclosure, and annual pay uses
   unrounded means.
9. **The average weekly wage is not a wage rate** and `oty_*` is not the news release's (adjusted) change:
   [derived measures](methodology_and_comparability.md#derived-measures).

## Files

| File | Content |
|---|---|
| [qcew_data_dictionary.md](qcew_data_dictionary.md) | Raw tables `lake.raw.bls.qcew.*`, field by field |
| [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md) | Row key; area, ownership, industry and aggregation-level codes; `EN` series ids; joins to CES, SAE, OEWS, HMDA |
| [methodology_and_comparability.md](methodology_and_comparability.md) | Coverage, concepts, derived measures, disclosure and suppression by era, breaks between years, revisions |
| [measured_file_facts.md](measured_file_facts.md) | What the raw files were measured to contain: shape, what nests, how BLS computes each column, older files |
| [clean_tables.md](clean_tables.md), [qcew_clean_data_dictionary.md](qcew_clean_data_dictionary.md) | The twelve `lake.data.bls.qcew` tables: how they are derived and queried safely; field by field |

## References

| Document | What it covers |
|---|---|
| [QCEW home](https://www.bls.gov/cew/) and [overview](https://www.bls.gov/cew/overview.htm) | Entry point; coverage, exclusions, uses |
| [Questions and answers](https://www.bls.gov/cew/questions-and-answers.htm) | Suppression by era, totals versus sums, revisions, NAICS versions, the MSA change |
| [Handbook of Methods: QCEW](https://www.bls.gov/opub/hom/cew/home.htm) | Concepts, sources, design, calculation, history |
| [Field definitions](https://www.bls.gov/help/def/ew.htm) | Employment, wages, establishments; weekly wage and annual pay |
| [Quarterly](https://www.bls.gov/cew/about-data/downloadable-file-layouts/quarterly/naics-based-quarterly-layout.htm) and [annual](https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm) file layouts | Fields of the single files |
| [Classifications](https://www.bls.gov/cew/classifications/) | Area, industry, ownership, size and aggregation-level codes and crosswalks |
| [Revisions](https://www.bls.gov/cew/revisions/) and its [CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv) | Revision schedule; every published vintage of the U.S. and state totals from 2017 |
| [Release calendar](https://www.bls.gov/cew/release-calendar.htm), [news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm) | Release dates; dated log of changes and anomalies |
| [Employment and Wages, Annual Averages](https://www.bls.gov/cew/publications/employment-and-wages-annual-averages/current/) | Annual headline totals |
| [County Employment and Wages, Q1 2026](https://www.bls.gov/news.release/cewqtr.nr0.htm) | The latest release: 154.8 million jobs, $1,654 a week |
