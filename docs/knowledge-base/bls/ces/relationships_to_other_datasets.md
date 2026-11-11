# CES national: relationships to other datasets

How `lake.raw.bls.ces.*` relates to the other datasets in the lake and to the main external employment statistics, which keys line up, and which comparisons are valid. CES values quoted are from the files stamped 2026-11-06.

## Summary

| Dataset | Link to CES national | Usable key | Main trap |
|---|---|---|---|
| [QCEW](../qcew/README.md) | QCEW is the CES sampling frame and the annual benchmark source | National totals by ownership; NAICS code at matching detail and vintage | Different scope (about 2% level gap); QCEW history is not reclassified, CES history is |
| [SAE (`sm`)](../sae/README.md) | Same survey and sample, estimated separately by state and metro area | `industry_code` at supersector level, `data_type_code`, `seasonal`, `year`, `period` | States do not sum to national; codes `43`/`44` differ |
| [OEWS](../oews/README.md) | Independent survey; shares the QCEW frame and NAICS 2022 | NAICS code after normalising both sides | Different reference period, pooling and concepts; not a time series |
| [HMDA](../../ffiec/hmda/README.md) | None | None (CES national has no geography) | - |

## QCEW

QCEW is a quarterly census of jobs covered by unemployment insurance, published about 5 to 6 months after the quarter ([QCEW overview](https://www.bls.gov/cew/overview.htm)). CES depends on it twice:

- **Frame.** The CES sample is drawn from the BLS Longitudinal Database, built from QCEW records ([HOM design](https://www.bls.gov/opub/hom/ces/design.htm)). New firms reach the frame months after they open, which is the reason for the CES birth-death model ([birth-death page](https://www.bls.gov/web/empsit/cesbd.htm)).
- **Benchmark.** Each February the not seasonally adjusted March level of CES is replaced by a universe count that is about 97% QCEW employment and about 3% employment outside UI coverage, estimated from other sources ([benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm), [HOM concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)). Details in [revisions_and_breaks.md](revisions_and_breaks.md#annual-benchmark).

So CES is anchored to QCEW in one month a year, and only up to the last benchmarked March. Everything after that March is sample movement plus birth-death forecasts.

### Concept differences

| Aspect | CES national | QCEW |
|---|---|---|
| Source | Sample survey of about 622,000 worksites | Administrative count of all UI-covered establishments |
| Employment | Jobs paid in the pay period including the 12th | Same reference period, UI-covered jobs |
| Scope | Nonfarm payroll: excludes agriculture (except logging), private households; includes UI-exempt jobs such as railroads, some nonprofits and religious organizations, students | UI-covered: includes covered agriculture and private households; excludes railroads and other UI-exempt jobs |
| Pay | Regular payroll only; excludes irregular bonuses | Total quarterly wages including bonuses (see the [QCEW knowledge base](../qcew/README.md)) |
| Geography | Nation only (50 states and DC) | County, MSA, state, nation |
| Frequency and lag | Monthly, 3 weeks | Monthly employment within a quarterly release, 5 to 6 months |
| Unit of `value` | Thousands of jobs | Jobs |
| Revisions | Monthly and annual, in place | Quarterly files revised within the year |
| Industry history | Reconstructed on NAICS 2022 back to 1990 or earlier | Each year is on the NAICS version in force at the time ([QCEW industry classification](https://www.bls.gov/cew/classifications/industry/home.htm)) |

Sources for the scope column: [HOM CES concepts](https://www.bls.gov/opub/hom/ces/concepts.htm), [HOM QCEW concepts](https://www.bls.gov/opub/hom/cew/concepts.htm), [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm).

### Size of the gap

March 2025, not seasonally adjusted. CES values are `CEU0000000001`, `CEU0500000001` and their difference; QCEW values were read from the BLS public API by the project on 2026-11-09 (series `ENUUS000105..`, not in the lake as quoted, so treat as indicative):

| | CES (jobs) | QCEW (jobs) | CES minus QCEW |
|---|---:|---:|---:|
| Total | 157,540,000 | 154,686,369 | +2.85 million (+1.8%) |
| Private | 133,646,000 | 131,752,512 (including 1,113,783 in NAICS 11) | +1.89 million |
| Government | 23,894,000 | 22,933,857 | +0.96 million |

The gap is scope, not error: CES adds non-covered employment and drops most of agriculture. A CES-to-QCEW ratio far from this range at national level indicates a mismatch of vintage, units or ownership, not an economic signal.

### Joining

- **Totals.** CES total private (`05000000`) corresponds to QCEW private ownership, all industries. CES government (`90000000`, with `90910000`/`90920000`/`90930000`) corresponds to QCEW federal, state and local ownership. CES government is every government-owned establishment regardless of activity; it is not NAICS sector 92.
- **Month.** Compare CES `period` `M01`-`M12` with the matching QCEW monthly employment level, and multiply CES by 1,000. Use `U` series; QCEW is not seasonally adjusted.
- **Detailed industries.** `ces.industry.naics_code` is a usable NAICS key only on the 703 rows where it is a plain code. The other rows are CES combinations (`21221,3,9`), partials (`part 238`) or aggregates (`-`) and need a hand-built mapping. See [series_id_and_classifications.md](series_id_and_classifications.md#naics_code-is-free-text).
- **Supersectors.** QCEW has its own supersector rollups whose content differs from CES supersectors (QCEW groups NAICS 11 with 21; CES `10` is NAICS 21 plus logging; QCEW has public administration, CES has government by ownership). Do not join on supersector names.
- **NAICS vintage.** A CES series for an industry redefined in 2022 is a reconstruction for earlier years, while QCEW data for those years use the older codes. Detailed CES-to-QCEW comparisons are sound only for 2022 onward, or for industries unchanged across NAICS revisions.
- **Vintage.** Record `dd_as_at_date` of the CES pull with any comparison: CES values for the benchmark window change every February, and both sources are revised after first publication.

## SAE: CES state and metro area (`sm`)

Same survey, same sample, same concepts, same reference period ([HOM presentation](https://www.bls.gov/opub/hom/ces/presentation.htm)). Differences that matter:

- **Independent estimation.** State and area estimates are produced separately and are not forced to sum to the national figure; BLS compiles no sum-of-states series ([SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm), [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)). For March 2025, statewide `sm` total nonfarm (`U`) summed over the 50 states and DC was 157,504,700 against 157,540,000 national, a 0.02% gap (computed by the project on the `sm` files stamped 2026-10-20). The gap is not constant and is larger for months after the benchmark and for individual industries.
- **Puerto Rico and the Virgin Islands** have `sm` series but are not part of the national total.
- **Benchmark timing differs.** National CES replaces only the March level; SAE replaces data through a later month and publishes later (see the [SAE knowledge base](../sae/README.md)). Between the two benchmark releases the programs can disagree on recent growth.
- **Industry codes overlap partly.** `sm` uses about 310 codes against 850 here. Supersector codes mean the same in both except `43` and `44`: in `ce`, `43000000` is transportation and warehousing and utilities are `44220000`; in `sm`, `43000000` includes utilities and there is no supersector `44`. `sm` also has `15000000` (mining, logging and construction), which does not exist in `ce`.
- **Measures.** `sm` has no women employees, real earnings, hours and payroll indexes, aggregates or overtime. Data type codes that exist in both mean the same, except the diffusion indexes `21`-`24`: here they average over industries, in `sm` over areas.
- **Release.** National data come out about two weeks before the state data for the same month, so the latest national month has no `sm` counterpart for part of each month.

Join on `industry_code`, `data_type_code`, `seasonal`, `year`, `period`; there is no shared `series_id`.

## OEWS

OEWS estimates employment and wages by occupation, once a year, from a separate survey ([OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm)). It shares the QCEW frame and the NAICS 2022 classification with CES but little else:

| Aspect | CES national | OEWS |
|---|---|---|
| Dimension | Industry only; no occupation | Occupation, by area or by industry (national) |
| Reference | Every month | May, built from six semiannual panels over three years |
| Employment level | Benchmarked to March QCEW | Scaled to the average of May and the previous November QCEW |
| Time series use | Designed for it | Discouraged by BLS ([OEWS FAQ](https://www.bls.gov/oes/oes_ques.htm)) |
| Wages | Average hourly earnings = payroll / hours paid, including overtime pay | Straight-time wage rates by occupation; excludes overtime pay and nonproduction bonuses |
| Scope | Nonfarm payroll | Similar, also excludes most of agriculture and private households |

- Industry keys: OEWS industry codes are NAICS padded to 6 characters with sector ranges and ownership-based government codes. The 6-digit part of a CES `industry_code` equals an OEWS code only for a minority of industries (301 of 850 on the files compared by the project); normalise both sides to NAICS rather than joining the raw strings.
- CES average hourly earnings for an industry and the OEWS mean hourly wage for the same industry differ by construction (overtime, hours paid versus hours worked, reference period). They are not substitutes.
- Valid uses together: OEWS occupational shares within an industry applied to a CES industry employment level for the same May; CES as the monthly indicator between OEWS annual points.

## HMDA

HMDA is loan-level mortgage data keyed by lender (LEI) and property geography. CES national has neither lenders nor geography, so there is no join. The only relation is contextual: mortgage lenders fall in CES supersector `55` (financial activities), whose employment series can be read alongside national HMDA volumes by year. Geographic joins to HMDA go through [SAE](../sae/README.md), not through this dataset.

## Datasets outside the lake

| Dataset | Relation to CES national |
|---|---|
| Current Population Survey (household survey) | Published in the same Employment Situation release. Counts people, not jobs; includes the self-employed, agriculture, private households and people on unpaid leave; reference week rather than pay period. Levels and monthly changes differ by design ([comparison of the two surveys](https://www.bls.gov/web/empsit/ces_cps_trends.htm), [technical note](https://www.bls.gov/news.release/empsit.tn.htm)) |
| Consumer Price Index | Deflator for data types `12`, `13`, `31`, `32` (CPI-U for AE, CPI-W for PE). A month without CPI has no real earnings (October 2025) |
| JOLTS | Its employment levels are aligned to CES employment each month ([HOM JOLTS calculation](https://www.bls.gov/opub/hom/jlt/calculation.htm)) |
| Employment Cost Index | BLS's recommended measure of pure labor-cost change; CES average hourly earnings are affected by workforce mix ([CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm)) |
| CES vintage data | As-first-published CES values; the only source for earlier vintages ([vintage data](https://www.bls.gov/web/empsit/cesvininfo.htm)) |
| SIC-based CES (`ee`) | Frozen pre-2003 database on the SIC basis; not comparable with `ce` ([data access tips](https://www.bls.gov/web/empsit/cestips.htm)) |

## Safe and unsafe operations

| Operation | Verdict | Why |
|---|---|---|
| `ces.data_*.series_id` to `ces.series.series_id` | Safe | Every data id is in the catalogue; ids are unique |
| `ces.series` to `ces.industry`, `ces.supersector`, `ces.datatype`, `ces.seasonal`; data `period` to `ces.period` | Safe | Complete code lists; keep codes as strings |
| CES national `U` total private or government against QCEW ownership totals, same month | Safe with care | Expect CES about 1 to 4% higher; note the CES vintage |
| CES supersector to `sm` supersector | Safe except `43`, `44` | Utilities are placed differently |
| Sum of `sm` states against `ce` | Indicative only | Not constrained to agree; exclude Puerto Rico and the Virgin Islands |
| `ces.industry.naics_code` to QCEW or OEWS industry codes | Caution | Free text; only 703 plain codes; padding and ranges differ per program |
| Detailed industry against QCEW before 2022 | Unsafe for redefined industries | CES history is reconstructed to NAICS 2022, QCEW is not |
| CES earnings against QCEW average weekly wage or OEWS wages | Unsafe as a level comparison | Different pay concepts |
| CES against household-survey employment | Unsafe as a level comparison | Jobs versus people, different scope |
| Summing `value` across supersectors, display levels, `S` and `U`, or data types | Unsafe | Overlapping aggregates; mixed units |
| Combining `ces.industry` from one pull with data from another | Unsafe | Codes change at NAICS revisions and annual reviews |

## References

| Document | What it covers |
|---|---|
| [CES national benchmark article](https://www.bls.gov/web/empsit/cesbmart.htm) | Benchmark to QCEW plus non-covered employment |
| [HOM CES: design](https://www.bls.gov/opub/hom/ces/design.htm) | QCEW-based sampling frame |
| [HOM CES: concepts](https://www.bls.gov/opub/hom/ces/concepts.htm) | CES scope; share of the benchmark supplied by QCEW |
| [HOM QCEW: concepts](https://www.bls.gov/opub/hom/cew/concepts.htm) | QCEW coverage and comparison with CES and other programs |
| [QCEW industry classification](https://www.bls.gov/cew/classifications/industry/home.htm) | NAICS version used for each QCEW year |
| [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm) | CES versus QCEW and CPS; sum of states; earnings caveats |
| [SAE questions and answers](https://www.bls.gov/sae/questions-and-answers.htm) | State estimates versus national |
| [Comparing the household and payroll surveys](https://www.bls.gov/web/empsit/ces_cps_trends.htm) | CES versus CPS concept table |
| [OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm), [OEWS FAQ](https://www.bls.gov/oes/oes_ques.htm) | OEWS concepts, benchmark, time-series caveat |
| [BLS employment programs overview](https://www.bls.gov/bls/employment.htm) | Side-by-side summary of BLS employment statistics |
