# OEWS relationships and crosswalks

How OEWS relates to the other datasets in the lake and to external classifications: where its numbers come from, why they disagree with neighbouring statistics, which keys join, and which joins are traps. Sibling knowledge bases: [QCEW](../qcew/README.md), [CES national](../ces/README.md), [CES state and area](../sae/README.md), [HMDA](../../ffiec/hmda/README.md).

## Lineage between the BLS programs

| Link | Detail | Source |
|---|---|---|
| QCEW -> OEWS frame | The OEWS sample is drawn from state unemployment insurance files, the QCEW universe | [technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm) |
| QCEW -> OEWS employment | Each establishment's population employment is the average of its QCEW employment for the reference May and the preceding November. Benchmark factors by area, industry and size are used for model fitting only | [calculation](https://www.bls.gov/opub/hom/oews/calculation.htm) |
| QCEW -> CES | CES is benchmarked annually to QCEW (national: March levels). QCEW describes itself as the employment benchmark for CES and OEWS | [QCEW overview](https://www.bls.gov/cew/overview.htm), [CES benchmark notes](https://www.bls.gov/web/empsit/cestn.htm) |
| CES -> OEWS | None. OEWS does not use CES | [calculation](https://www.bls.gov/opub/hom/oews/calculation.htm) |
| OEWS -> others | Input to the BLS Employment Projections National Employment Matrix, with CES and CPS | [projections data overview](https://www.bls.gov/emp/documentation/data-overview.htm) |

OEWS total employment is therefore tied to QCEW but equal to neither QCEW nor CES: the scope differs, the staffing patterns are pooled over three years, and published values are rounded to 10.

## Concept differences

| Concept | OEWS | QCEW | CES |
|---|---|---|---|
| Count | Jobs, wage and salary ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)) | Filled jobs covered by unemployment insurance ([concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)) | Jobs on nonfarm payrolls ([concepts](https://www.bls.gov/opub/hom/ces/concepts.htm)) |
| Reference | May, pooled over six panels in three years | Pay period including the 12th of each month; wages are quarterly totals | Pay period including the 12th of each month |
| Frequency | Annual | Quarterly (monthly employment) | Monthly |
| Breakdown | Occupation x area, occupation x national industry | Industry x ownership x county | Industry x nation / state / metro |
| Scope differences | Excludes most agriculture, private households, federal legislative and judicial branches; includes Guam | UI and UCFE covered jobs incl. covered agriculture and households; no Guam | Nonfarm; adds jobs not covered by UI |
| Pay concept | Straight-time rate: includes tips and commissions, excludes overtime and nonproduction bonuses; annual = hourly x 2,080 | Total payroll in the quarter incl. bonuses, stock options and overtime, divided by employment | Average hourly and weekly earnings of payroll |
| Suppression | Row absent, or null with a footnote | See the QCEW knowledge base | n/a |

Do not compare levels across programs as if they measured the same thing: OEWS `annual_mean_wage` against QCEW average annual pay differs by hours worked, overtime and bonuses; OEWS `employment` against CES or QCEW differs by scope and timing.

## Join keys

| OEWS side | Other side | Key | Caveat |
|---|---|---|---|
| `oews.national` (`industry_code = '000000'`) | `oews.geo` | (`year`, `occupation_code`) | Exact: the `national` rows of `oews.geo` equal those rows |
| `oews.geo` state | QCEW state, CES state | State FIPS = `substr(geo_area, 1, 2)`; QCEW `area_fips` = FIPS + `000` | OEWS has Guam, QCEW does not |
| `oews.geo` metro | QCEW MSA | `'C' \|\| substr(geo_area, 3, 4)`: QCEW uses `C` + the first four digits of the 5-digit CBSA code ([area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm)) | Same delineation only for QCEW 2024 and later with OEWS May 2024 and later. QCEW MSA data are area totals only from 2025 Q2 |
| `oews.geo` metro | CES state and area | 5-digit CBSA = `substr(geo_area, 3)` | Same delineation from CES January 2025 data ([notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm)) |
| `oews.geo` metro | County data (QCEW county, HMDA `county_code`) | County -> CBSA delineation of the matching vintage ([Census delineation files](https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html), [QCEW county-MSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm)) | Many counties to one metro; aggregate the county side first |
| `oews.geo` nonmetro | County data | OEWS area definitions workbook only ([area definitions](https://www.bls.gov/oes/current/msa_def.htm)) | Not a CBSA; no code outside OEWS. Not in the lake |
| `occupation_code` | SOC, O*NET, Census occupation lists | Re-insert the hyphen: `left(c, 2) \|\| '-' \|\| right(c, 4)` | OEWS aggregates match no SOC detailed code; see below |
| `industry_code` | QCEW / CES industry codes | Explicit map | Not NAICS: sector ranges, zero padding, `999xxx` ownership codes; see [identifiers_and_classifications.md](identifiers_and_classifications.md) |

There is no establishment or firm identifier in OEWS, so nothing joins to HMDA lenders (LEI) or to any firm-level data.

## Area delineation vintages

The CBSA code is stable while the set of counties behind it changes. A join on the code is only meaningful when both sides use the same OMB delineation.

| Program | Delineation in use | Source |
|---|---|---|
| OEWS | 2000-census areas from May 2005; 2010-census areas from May 2015; Bulletin 17-01 in May 2023; Bulletin 23-01 (2020 census) from May 2024. NECTAs in New England before May 2024. No metropolitan divisions since May 2018 | [history](https://www.bls.gov/opub/hom/oews/history.htm), [FAQ](https://www.bls.gov/oes/oes_ques.htm), [May 2023 notes](https://www.bls.gov/oes/2023/may/oes_tec.htm) |
| QCEW | December 2003 definitions for 1990-2012; February 2013 for 2013-2023; July 2023 (Bulletin 23-01) from 2024 | [area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm) |
| CES state and area | Bulletin 23-01 with January 2025 data; NECTAs dropped | [notice](https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm) |
| HMDA | 2020 OMB definitions and 2020 census tracts for 2022 data ([CFPB summary](https://www.consumerfinance.gov/data-research/hmda/summary-of-2022-data-on-mortgage-lending)); Bulletin 23-01 from the 2024 reporting year (vendor report only, unverified against FFIEC) | see the HMDA knowledge base |

Bulletin 23-01 (2023-07-21) defines 393 MSAs, 37 metropolitan divisions and 542 micropolitan areas, with Connecticut planning regions as county equivalents ([bulletin](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf)).

Specific traps:

- **OEWS May 2023 and earlier against QCEW 2013-2023.** Same codes, different vintages (OEWS followed OMB updates; QCEW held the February 2013 definitions). County composition can differ.
- **New England before May 2024.** OEWS areas were NECTAs (town-based), with codes that are not CBSA codes.
- **Metropolitan divisions.** HMDA's `derived_msa_md` holds the division code where an MSA has divisions (rule dating from 2004, [NY Fed circular 11563](https://www.newyorkfed.org/banking/circulars/11563.html); current FFIEC wording not checked, unverified). OEWS reports only the parent MSA, so a direct code join silently drops the largest metros. Map divisions to their MSA with the delineation file first.
- **Connecticut.** Counties were replaced by nine planning regions as county equivalents; QCEW uses the new codes from 2024 data (unverified; see the QCEW knowledge base) and OEWS areas are built from them from May 2024.
- **Multi-state metros.** `oews.area.state_code` is one primary state. Use the delineation file, or the postal codes in `geo_name`, for the state set.
- **Micropolitan areas** exist in QCEW with the same `C` + 4 digits form; OEWS has none (their counties are inside OEWS nonmetro areas).

## Occupation crosswalks

| Target | Relationship | Source |
|---|---|---|
| 2018 SOC | OEWS codes are 2018 SOC codes without the hyphen, except broad-level and OEWS-specific aggregates. SOC has 867 detailed occupations; OEWS publishes about 830 categories | [FAQ](https://www.bls.gov/oes/oes_ques.htm), [occupation definitions](https://www.bls.gov/oes/oes_doc.htm) |
| 2010 SOC | Official 2010 to 2018 crosswalk; splits and merges are many-to-many | [SOC crosswalks](https://www.bls.gov/soc/2018/crosswalks.htm) |
| May 2019-2020 hybrid | OEWS-only structure combining 2010 and 2018 SOC | [hybrid structure workbook](https://www.bls.gov/oes/oes_2019_hybrid_structure.xlsx) |
| O*NET-SOC 2019 | 8-digit codes (`15-1252.00`) built on the 2018 SOC; several O*NET occupations can share one SOC code | [O*NET crosswalks](https://www.onetcenter.org/crosswalks.html) (not fetched, unverified) |
| Census occupation codes (ACS, CPS) | 4-digit codes, coarser than SOC detailed occupations; many SOC to one Census code | [Census code lists](https://www.census.gov/topics/employment/industry-occupation/guidance/code-lists.html) (not fetched, unverified) |

Person-based sources (CPS, ACS) count workers by main job and include the self-employed; OEWS counts jobs and excludes them, so occupational employment does not match even after a perfect code crosswalk.

## Industry crosswalks

- OEWS uses 2022 NAICS from May 2022; QCEW adopted it with 2022 Q1 data ([QCEW NAICS 2022](https://www.bls.gov/cew/classifications/industry/naics-2022.htm)) and CES national with January 2023 data ([CES NAICS conversion](https://www.bls.gov/ces/naics/)). For May 2022 onward the NAICS basis agrees across the three.
- Mapping an OEWS `industry_code` to NAICS: strip trailing zeros for plain codes (`113300` -> 1133); expand sector ranges (`31--34` -> 31, 32, 33; `44--46` -> 44, 45; `48--50` -> 48, 49); treat ownership-split codes (`611xx2/3/5`, `622xx2/3/5`) as NAICS + owner. Some published "4-digit" codes are OEWS combinations of several NAICS industry groups; the [industry titles workbook](https://www.bls.gov/oes/oes_doc.htm) lists them.
- Government: OEWS `999100` / `999200` / `999300` correspond to ownership (federal, state, local) rather than to NAICS 92. In QCEW the nearest equivalent is `own_code` 1 / 2 / 3 across all industries, minus the schools, hospitals, postal service and local gambling that OEWS files under their NAICS industries. An exact reconciliation was not attempted (unverified).

## Summary of safe and unsafe uses

| Use | Verdict |
|---|---|
| Join `oews.national` to `oews.geo` on (`year`, `occupation_code`) | Safe |
| State-level joins to QCEW and CES on state FIPS | Safe as keys; levels still differ by concept |
| Metro joins to QCEW (2024+) and CES (2025+) on CBSA | Safe as keys for OEWS May 2024 and later |
| Metro joins across delineation vintages, or to HMDA MSA/MD codes without mapping divisions | Unsafe |
| Treating a nonmetro `geo_area` as a CBSA or county set | Unsafe |
| Comparing OEWS wages with QCEW average pay, or OEWS employment with QCEW/CES levels | Unsafe without reconciling concepts |
| Stacking `year`s as a panel | Discouraged by BLS; see [comparability_over_time.md](comparability_over_time.md) |
| Firm- or establishment-level joins | Impossible: no identifier |
