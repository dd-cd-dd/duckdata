# SAE and other datasets: crosswalks and concept gaps

How `lake.raw.bls.sae.*` relates to the other datasets in the lake, which keys line up, and why the numbers differ when they do. Code systems of SAE itself are in [series_id_and_classifications.md](series_id_and_classifications.md).

## Summary

| Dataset | Shares with SAE | Key crosswalk | Main trap |
|---|---|---|---|
| [CES National (`ce`)](../ces/README.md) | Survey, sample, concepts, code design | `industry_code` (partial) | States do not sum to national; `43`/`44` differ |
| [QCEW](../qcew/README.md) | Employment concept, reference period; QCEW is SAE's frame and benchmark | State FIPS; CBSA code | Coverage differences; delineation vintage; units |
| [OEWS](../oews/README.md) | Nonfarm wage-and-salary scope, CBSA areas | State FIPS; CBSA code | OEWS is not a time series; no divisions |
| [HMDA](../../ffiec/hmda/README.md) | Metro geography only | MSA/MD code | `99999` means the opposite; vintages before 2024 |

## CES National

SAE and CES National come from the same monthly survey and the same sample, but are estimated separately, at different times, with different cell structures and models.

- **No additivity.** BLS: state estimates "are not forced to sum to national totals", and BLS does not compile a sum-of-states series ([state release technical note](https://www.bls.gov/news.release/laus.tn.htm), [Q&A](https://www.bls.gov/sae/questions-and-answers.htm)). The links that do exist are indirect: state birth-death forecasts are controlled to the national forecast ([HOM calculation](https://www.bls.gov/opub/hom/sae/calculation.htm)).
- **Different benchmarks.** National CES is benchmarked to the March QCEW level and published in February; SAE uses QCEW through September and publishes in March ([benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)). The two can disagree on direction for the same period.
- **Series id.** `ce` ids are 13 characters (`CE` + seasonal + industry + data type) with no geography ([series ID formats](https://www.bls.gov/help/hlpforma.htm)). There is no id-level join; join on `industry_code`, `data_type_code`, `seasonal`, `year`, `period`.
- **Industry codes overlap partly.** 282 of the 310 `sm` codes exist among the 850 `ce` codes; 28 do not; 23 shared codes have titles that differ beyond letter case (lake, 2026-10-20 vintage).

  | Code | In `sm` | In `ce` |
  |---|---|---|
  | `43000000` | Transportation, Warehousing, and Utilities | Transportation and warehousing only |
  | Utilities | `43220000` | `44220000` (supersector `44`, absent from `sm`) |
  | `15000000` | Mining, Logging and Construction | absent |
  | `43400089` | Transportation and Warehousing | absent; the equivalent is `43000000` |

  Supersectors `00`, `05`, `06`, `07`, `08`, `10`, `20`, `30`, `31`, `32`, `40`, `41`, `42`, `50`, `55`, `60`, `65`, `70`, `80`, `90` mean the same in both.
- **Data types.** `sm` has 13 of the `ce` data types and the same codes for them. Real (CPI-deflated) earnings, indexes of hours and payrolls, overtime hours and women employees exist only in `ce`. The diffusion indexes share codes `21`-`24` but average over industries in `ce` and over areas in `sm`.
- **Units.** Both report employment in thousands.

## QCEW

QCEW is a quarterly census of establishments covered by unemployment insurance. It is the sampling frame for CES and the source of the annual benchmark, so SAE `U` employment for benchmarked months is QCEW plus an adjustment, not an independent measurement ([HOM QCEW concepts](https://www.bls.gov/opub/hom/cew/concepts.htm), [benchmark article](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)).

### Why levels differ

| Aspect | SAE | QCEW |
|---|---|---|
| Source | Sample of about 622,000 worksites plus models | Census of UI-covered employers |
| Employment concept | Jobs in the pay period including the 12th, by place of work | Same |
| Agriculture, private households | Excluded | Included where UI-covered |
| Noncovered employment (railroads, religious organizations, some others) | Included, about 3% of scope | Excluded |
| Unit of employment | Thousands | Jobs |
| Frequency and lag | Monthly, about 5 weeks | Monthly values published quarterly, 5 to 6 months after the quarter |
| Seasonal adjustment | `S` and `U` | Not adjusted |
| Earnings | Average hourly and weekly earnings, regular pay, private sector only | Total quarterly wages including bonuses, all ownerships |
| Government | Supersector `90` by ownership, includes public schools and hospitals | NAICS industry plus ownership code |

Sources: [HOM QCEW concepts](https://www.bls.gov/opub/hom/cew/concepts.htm), [SAE Q&A](https://www.bls.gov/sae/questions-and-answers.htm), [CES FAQ](https://www.bls.gov/web/empsit/cesfaq.htm).

Consequences:

- Compare only `seasonal` = `U` with QCEW, and multiply SAE by 1,000.
- Even in benchmarked months SAE total nonfarm is not equal to QCEW total employment, because of the scope differences above. The closest QCEW counterpart of an SAE industry is the sum over ownerships for private industries, and the ownership split (federal, state, local) for supersector `90`.
- For months after the last benchmarked September, SAE is a sample estimate that will be revised toward QCEW. The difference between the two is a forecast of the next benchmark revision; BLS uses exactly this for its preliminary benchmark: prior-year March noncovered employment + current March QCEW - current March CES ([preliminary benchmark release](https://www.bls.gov/news.release/presae.nr0.htm)).
- SAE `M13` for a `U` employment series is conceptually comparable to the QCEW annual average.

### Area crosswalk

Rules from the [QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm):

| SAE | QCEW `area_fips` |
|---|---|
| `state_code` `SS`, `area_code` `00000` | `SS000` |
| MSA `area_code` `NNNNN` (ends in 0) | `C` + first 4 digits (`33100` -> `C3310`) |
| Metropolitan division codes | none: QCEW publishes no divisions |
| `93561` New York City | none as an area; would have to be built from counties (composition unverified) |
| `00`/`99` pseudo-states | no counterpart for diffusion indexes |

Caveats:

- **Delineation vintage.** SAE history is entirely on the July 2023 delineations. QCEW uses the delineations of the time: December 2003 definitions for 1990-2012 data, February 2013 for 2013-2023, July 2023 from 2024 ([county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm)). The same code before 2024 can denote a different set of counties. For a consistent comparison, rebuild the area from QCEW county rows using the July 2023 crosswalk.
- **Industry detail by MSA has ended in QCEW.** Beginning with third-quarter 2025 data (released 2026-03-10) QCEW publishes only total covered employment and wages per MSA; industry detail must be summed from counties ([QCEW notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm)).
- **Connecticut.** QCEW uses the nine planning regions as county equivalents from 2024 data. SAE has no county level, so only the composition of Connecticut MSAs is affected.
- **NAICS vintage.** QCEW data for 2017-2021 are on NAICS 2017 and switch to NAICS 2022 with first-quarter 2022 ([NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm)); SAE history is all NAICS 2022. Detailed-industry comparisons before 2022 cross a classification change in retail trade, information and a few other sectors.

## OEWS

OEWS gives employment and wages by occupation, annually, for states, metropolitan areas and nonmetropolitan areas. SAE has no occupation dimension; the overlap is total and industry-level employment by area.

- **Area codes.** OEWS `area_code` is 7 characters: `'00' + CBSA code` for a metropolitan area (`0014460`), `SS00000` for a state, `SS000NN` for OEWS-defined nonmetropolitan areas ([`oe.area`](https://download.bls.gov/pub/time.series/oe/oe.area)). So `'00' || sm.area_code` joins MSAs. OEWS has no metropolitan divisions and no New York City area; SAE has no nonmetropolitan areas.
- **Vintage.** OEWS adopted the July 2023 delineations with the May 2024 estimates and NAICS 2022 with May 2022 ([OEWS technical notes](https://www.bls.gov/oes/current/oes_tec.htm), [NAICS schedule](https://www.bls.gov/bls/naics-implementation-schedule.htm)). Earlier OEWS years use earlier area definitions for the same code.
- **Not a time series.** OEWS estimates pool three years of sample and BLS advises against year-to-year comparison ([OEWS Q&A](https://www.bls.gov/oes/oes_ques.htm)). SAE is the dataset for change over time; OEWS is for occupational structure at a point in time.
- **Levels.** OEWS sets each in-scope establishment's employment to the average of its May and November QCEW employment, so occupational estimates sum to a QCEW-based total ([HOM OEWS calculation](https://www.bls.gov/opub/hom/oews/calculation.htm)); its scope (nonfarm wage and salary jobs, excluding private households) is close to but not identical with CES ([HOM OEWS concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)). OEWS area totals will be near, not equal to, SAE total nonfarm for May.
- **Wages.** OEWS wages are straight-time gross pay by occupation; SAE earnings are average payroll per hour paid, including overtime premiums. They are not interchangeable.

## HMDA

HMDA is loan-level mortgage data and has no conceptual link to SAE. The only bridge is metropolitan geography, e.g. to attach local labour-market conditions to lending.

- **Key.** HMDA `derived_msa_md` is a 5-digit MSA or metropolitan division code ([LAR data fields](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields)). Where an MSA has divisions, HMDA reports the division, and SAE publishes both, so `derived_msa_md` = `sae.area.area_code` matches at the correct level in either case.
- **Vintage.** HMDA follows the delineations in force for each reporting year and does not restate. It adopted the July 2023 delineations for 2024 data; 2022-2023 data use the 2020 delineations (secondary source for the 2024 adoption: [summary of FFIEC changes](https://rataassociates.com/news/msamd-and-county-changes-for-the-2024-reporting-year/); [CFPB summary of 2023 data](https://www.consumerfinance.gov/data-research/hmda/summary-of-2023-data-on-mortgage-lending)). SAE restates all history on the current delineations. The join is therefore exact for HMDA 2024 onward and approximate earlier; for earlier years, map HMDA `county_code` to current CBSAs with the [Census delineation file](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html) instead.
- **Sentinels.** `99999` in HMDA means "not in an MSA/MD"; in `sae.area` it means "All Metropolitan Statistical Areas". Exclude both sides' sentinels before joining.
- **Finer geography.** HMDA has county and census tract; SAE stops at the metro area. County-level employment belongs to QCEW.
- **Entities.** HMDA identifies lenders by LEI. SAE publishes aggregates only and has no entity identifier, so no lender-level link exists.

## Join safety at a glance

| Join | Verdict | Condition |
|---|---|---|
| `state_code` to FIPS state in QCEW, OEWS, Census | Safe | Exclude `00` and `99` |
| `sae.series` to its own mapping tables | Safe | Keys are complete both ways |
| MSA `area_code` to QCEW `C`+4 digits or OEWS `00`+code | Safe within one vintage | QCEW 2024+, OEWS May 2024+ |
| `area_code` to HMDA `derived_msa_md` | Safe within one vintage | HMDA 2024+; drop `99999` |
| Supersector-level `industry_code`, `sm` to `ce` | Safe | Not for `15`, `43`, `44` |
| Detailed `industry_code`, `sm` to `ce` or to NAICS | Caution | Partial overlap; special codes are not NAICS |
| `U` employment to QCEW levels | Caution | Scope, units, benchmark status of the month |
| `S` series to QCEW | Wrong | QCEW is unadjusted |
| Same CBSA code across years in QCEW, OEWS, HMDA | Caution | Composition changes with each delineation |
| Sum of metro areas to a state, or of states to the nation | Wrong | Overlap, multi-state areas, no nonmetro remainder, independent estimation |
| Metropolitan division or `93561` to QCEW or OEWS | Not possible | No counterpart published |
