# QCEW comparability over time: vintages, breaks and revisions

"QCEW data are not designed as a time series" ([Q&A 17](https://www.bls.gov/cew/questions-and-answers.htm)). Each year is tabulated on the classifications and geography current for that year and earlier years are not recoded. This file lists what changes, when, and what it does to a series built from `qcew_qtrly_singlefile` or `qcew_annual_singlefile`. External facts were checked against the linked BLS pages on 2026-11-09 unless marked otherwise. Release mechanics and how the lake picks up changed files are in the [sourcing file](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md).

## Industry classification

| Data years (`year`) | Basis of `industry_code` | Notes |
|---|---|---|
| 1990-2000 | NAICS 2002, reconstructed from data originally coded to the 1987 SIC | Model-based recoding, not original reports. Less detail and fewer rows than later years; most suppressed cells are absent |
| 2001-2006 | NAICS 2002 | 2001 data, published in 2002, were the first QCEW publication on NAICS ([history](https://www.bls.gov/opub/hom/cew/history.htm)) |
| 2007-2010 | NAICS 2007 | |
| 2011-2016 | NAICS 2012 | |
| 2017-2021 | NAICS 2017 | |
| 2022 on | NAICS 2022 | Introduced with the 2022 Q1 full data release (2022-09-07) |

Sources: [Q&A 21](https://www.bls.gov/cew/questions-and-answers.htm), [industry classification](https://www.bls.gov/cew/classifications/industry/home.htm), [news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm).

- Break points for six-digit and some higher-level series: between 2006/2007, 2010/2011, 2016/2017 and 2021/2022. A code can be split, merged, renumbered or keep its number with changed content. The BLS rollup codes (`10`, `101`/`102`, `1011`-`1029`) and NAICS sectors are the most stable.
- `oty_*` across a break year is `N` for codes new in that year.
- No concordance is in the lake. Census publishes the [NAICS concordances](https://www.census.gov/naics/concordances/concordances.html) (page not fetched: it refuses automated clients); BLS publishes a per-version [NAICS hierarchy crosswalk](https://www.bls.gov/cew/classifications/industry/qcew-naics-hierarchy-crosswalk.htm).
- Before 1990 BLS has only all-industry totals on a NAICS basis (1975-1989) and SIC-based detail (1975-2000). Neither is in the lake.
- NAICS 2027: OMB proposed a 2027 revision on 2026-07-13 ([91 FR 42976](https://www.govinfo.gov/content/pkg/FR-2026-07-13/pdf/2026-14086.pdf)), intended for data referring to periods from 2027-01-01. No final decision or QCEW adoption date was found as of 2026-11-09 (unverified).

Reclassifications within a vintage (from the [news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm) as read by the project):

- From 2013: establishments in NAICS 525 (funds, trusts and other financial vehicles) and 814110 (private households) were reclassified, shifting employment between industries.
- Employers are reviewed on a rolling basis by the Annual Refiling Survey, and code changes take effect in the first quarter. BLS: "between fourth and first quarter, QCEW incorporates many changes in the basis of reporting" ([Q&A 11](https://www.bls.gov/cew/questions-and-answers.htm)). Q4-to-Q1 movements in detailed cells therefore mix real change with reclassification and relocation, and the same shows up in Q1 `oty_*` values.

## Ownership

- Oregon public universities moved from state (`own_code` 2) to local (`own_code` 3) government from 2016 Q1; the industry did not change ([Q&A 12](https://www.bls.gov/cew/questions-and-answers.htm)).
- Oregon elderly and disabled services workers moved from state government to private ownership from 2018 Q1 ([news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm), as read by the project).
- International government (`own_code` 4) is folded into private from 1995 ([ownership titles](https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm)).
- Disclosure of state and local government detail widened from 2022 Q1: see [disclosure_and_suppression.md](disclosure_and_suppression.md#government-data-since-2022).

## Geography

### Metropolitan areas

| Data years | Delineation used for `Cxxxx` and `CSxxx` codes |
|---|---|
| 1990-2012 | December 2003 definitions (applied retrospectively to the years before 2003) |
| 2013-2023 | February 2013 definitions |
| 2024 on | July 2023 definitions ([OMB Bulletin 23-01](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf)), first applied with the 2024 Q1 release |

Source: [area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm).

- History is not re-tabulated, so every MSA, MicroSA and CSA series has potential breaks between 2012/2013 and 2023/2024. The same code can cover a different set of counties, codes appear and disappear, and titles change. The combined rows `USMSA`, `USCMS` and `USNMS` break at the same points.
- QCEW, like CES, LAUS and OEWS, skipped the interim OMB bulletins of 2015-2020 and moved directly to the 2020-census-based delineations ([BLS announcement](https://www.bls.gov/bls/msa-redelineation-announcement.htm)).
- A consistent metro series must be built from county rows (`agglvl_code` 70-78) with one fixed vintage of the [county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm), subject to county-level suppression.

### End of MSA industry detail (2025)

BLS now publishes MSAs as total covered only. Its pages disagree on the first affected quarter: the [area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm) and [overview](https://www.bls.gov/cew/overview.htm) say "beginning in the 2nd quarter of 2025"; [Q&A 22](https://www.bls.gov/cew/questions-and-answers.htm) and the [notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm) say the third quarter of 2025. The 2025 quarterly file agrees with the latter: rows at `agglvl_code` 41-48 are populated for Q1 and Q2 and are all `-` placeholders for Q3 and Q4 (project profiling, 2026-11-09). In practice:

- 2025 Q3 on: only `agglvl_code` 40 carries MSA data. Levels 41-48 are absent from the 2026 file.
- `qcew_annual_singlefile` for 2025 has no MSA industry rows at all: levels 41-48 are absent (573,107 rows in the 2024 annual file, 0 in 2025; measured 2026-11-10), so the Q1-Q2 2025 detail has no annual counterpart.
- Later files will overwrite the 2025 partition until it is final; whether the Q1-Q2 2025 detail is retained is not stated (unverified).

### Counties

| Change | Effect on `area_fips` |
|---|---|
| Connecticut, 2024 | Nine planning regions (`09110`-`09190`) replace the eight counties (`09001`-`09015`) from 2024 Q1 data. Earlier years keep county codes, there is no one-to-one mapping, and every Connecticut sub-state series breaks between 2023 Q4 and 2024 Q1 ([area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm), [new 2024 Connecticut counties](https://www.bls.gov/cew/classifications/areas/new-2024-connecticut-counties.htm)) |
| Shannon County, SD | `46113` becomes Oglala Lakota County `46102` (Census effective 2015-05-01; QCEW from 2015 Q3) |
| Wade Hampton Census Area, AK | `02270` becomes Kusilvak Census Area `02158` (Census effective 2015-07-01; QCEW from 2015 Q3) |
| Bedford city, VA | `51515` merged into Bedford County `51019` (Census effective 2013-07-01) |
| Valdez-Cordova Census Area, AK | `02261` split into Chugach `02063` and Copper River `02066` (Census effective 2019-01-02) |
| Petersburg Borough, AK | `02195` created 2013 |

Census dates are from the [Census county changes list](https://www.census.gov/programs-surveys/geography/technical-documentation/county-changes/2010.html); QCEW timing for the two 2015 changes is from the [news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm). When QCEW adopted the other three, and whether it restated earlier quarters, was not verified against the data (unverified).

## Coverage and method changes

| When | Change | Source |
|---|---|---|
| 1989-1991 | Collection moved from reporting-unit to worksite basis, raising establishment counts | [history](https://www.bls.gov/opub/hom/cew/history.htm) |
| 2020 Q1 (second publication) and 2020 Q2 on | New imputation method for non-respondents; earlier data not revised. See [coverage_and_measures.md](coverage_and_measures.md#imputation-and-proration) | [imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm) |
| 2020 Q2-Q4 | A processing error in imputed employment (wages unaffected) was corrected in the full update of 2021-09-01 | [imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm) |
| 2022 Q1 | State and local government detail disclosed where states allow | [improved usability](https://www.bls.gov/cew/additional-resources/improved-usability-of-state-and-local-government-data.htm) |
| Ongoing | State UI coverage laws change (which workers are covered), shifting levels in individual states | [history](https://www.bls.gov/opub/hom/cew/history.htm) |

State-specific anomalies recorded in the [news release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm) (as read by the project): South Carolina data for 2018 Q1-Q3 were affected by reporting problems; Colorado industry and sub-state data were suspended from the 2024-11-20 release until 2025-02-19 during a UI system modernization. The notes page is the running log; consult it before interpreting a jump in a single state.

## Revisions

- Each quarter is preliminary when first published and is revised at every later quarterly release until the next year's first-quarter release: Q1 is published five times, Q2 four, Q3 three, Q4 two. After that the year is final and changes only through announced corrections ([revisions](https://www.bls.gov/cew/revisions/), [Q&A 7](https://www.bls.gov/cew/questions-and-answers.htm)).
- Annual averages for a year first appear with its Q4 data and are final with the following Q1 release.
- Typical size at national level: establishment counts rarely move more than 1% from initial to final, employment and wages rarely more than 0.1%. Establishment counts are usually revised down, employment and wages up. Larger recent cases: establishments about -2.1% for 2024 Q1 and -2.3% for 2025 Q1, employment +0.5% for 2022 Q2 ([revisions](https://www.bls.gov/cew/revisions/), as read by the project). Detailed cells can move far more, including changes of disclosure status.
- The files have no vintage or preliminary marker. BLS overwrites the yearly file, and the lake replaces the partition, so only the latest vintage is held; `dd_as_at_date` (the zip's `Last-Modified`, about a week before the release) dates it, while `dd_effective_date` keeps the month the quarter was first scheduled for whichever vintage is held. As of 2026-11-09 the lake's 2026 Q1 and all 2025 data are the vintage of the 2026-08-28 release: 2026 Q1 is preliminary, 2025 is final, and the 2025 annual averages are final.
- `oty_*` values embed the prior-year value as of the same release; see [coverage_and_measures.md](coverage_and_measures.md#over-the-year-changes-oty_).
- BLS publishes initial-to-final values for national and state totals from 2017 in a [revisions CSV](https://www.bls.gov/cew/revisions/qcew-revisions.csv) (not in the lake). Its "Final Value" equals the lake's total rows (`agglvl_code` 10 and 50) on all 2,160 figures for 2024 and 2025 (measured 2026-11-10). In those two years the first-published U.S. values differ from final by -0.02% to -0.19% for employment, -0.05% to -0.27% for wages and +0.6% to +2.4% for establishments; the largest state differences are 15.3% (establishments), 4.1% (employment) and 7.4% (wages, Wyoming 2024 Q4). The County Employment and Wages news release tables are never revised, so they can disagree with the files.

## Practical guidance

| Goal | Approach |
|---|---|
| National or state trend, all industries or by supersector | Usable across 1990 on, minding the reconstructed 1990-2000 period and 2020 imputation change |
| County total trend | Usable; handle Connecticut 2024 and the recoded counties |
| Six-digit industry trend | Restrict to one NAICS vintage or apply a concordance; expect Q1 reclassification steps |
| MSA trend | Fix one delineation and rebuild from counties, or stay inside one vintage (1990-2012, 2013-2023, 2024 on); industry detail ends at 2025 Q2 |
| Growth rates | Prefer own computation from level rows of the lake over `oty_*` when the two years were fetched at different vintages; treat the news release's adjusted figures as a different measure |

## References

| Document | What it covers |
|---|---|
| [QCEW questions and answers](https://www.bls.gov/cew/questions-and-answers.htm) | Q7 preliminary and final, Q11 Q4-to-Q1 changes, Q12 Oregon, Q17 not a time series, Q21 NAICS versions, Q22 MSA change |
| [News release notes](https://www.bls.gov/cew/about-data/news-release-notes.htm) | Dated log of classification, geography, disclosure and state-specific events |
| [Industry classification systems used by QCEW](https://www.bls.gov/cew/classifications/industry/home.htm) | NAICS and SIC version by data year |
| [QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm) | MSA delineation vintages, Connecticut |
| [MSA presentation change notice](https://www.bls.gov/cew/notices/2025/change-in-the-presentation-of-metropolitan-statistical-area-data-in-qcew.htm) | MSA totals only from 2025 |
| [County-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm) | County membership per delineation vintage |
| [OMB Bulletin 23-01](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf) | July 2023 delineations |
| [Census county changes 2010-2019](https://www.census.gov/programs-surveys/geography/technical-documentation/county-changes/2010.html) | County recodes and effective dates |
| [QCEW revisions](https://www.bls.gov/cew/revisions/) | Revision schedule and magnitudes |
| [Imputation methodology](https://www.bls.gov/cew/additional-resources/imputation-methodology.htm) | 2020 method change and correction |
| [Handbook of Methods: history](https://www.bls.gov/opub/hom/cew/history.htm) | Program history, SIC to NAICS, coverage changes |
| [Release calendar](https://www.bls.gov/cew/release-calendar.htm) | Release dates |
