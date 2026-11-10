# OEWS comparability over time

The clean tables hold one row set per `year`, May 2011 to May 2025, each built from that year's all-data workbook as BLS classified it. This file explains why those years are not a consistent panel and lists the dated breaks; the rows from May 2010-2011 on are the ones that fall inside the lake. Nothing is crosswalked between vintages (see the [clean schema](../../../dev/oews-clean-schema.md), section 9).

## BLS position

"The Bureau of Labor Statistics does not encourage the use of OEWS data for time-series analysis. If users choose to make such comparisons, we caution them to note the comparability issues and data limitations" ([FAQ, "Can OEWS data be used to look at changes in employment and wages over time?"](https://www.bls.gov/oes/oes_ques.htm)). The survey "is designed to create detailed cross-sectional occupational employment and wage estimates".

## Permanent features that blur change

| Feature | Effect |
|---|---|
| Three-year pooled sample | Each release combines six semiannual panels; two are replaced per year. Consecutive years share four of six panels, so year-over-year differences are heavily autocorrelated, and a sudden change in the population "will show up in the OEWS estimates only gradually" ([FAQ](https://www.bls.gov/oes/oes_ques.htm)) |
| Employment adjustment | Employment levels are set from QCEW for the two newest panels, but occupational shares come from all six. "To the extent that this assumption does not hold, the OEWS employment estimates will represent a moving average of staffing patterns over the three-year period" (same) |
| Wage updating | Wages from older panels are adjusted to the reference date by model (Employment Cost Index before May 2021). Both methods assume a detailed occupation's wage in an area moves like a broader group's (same) |
| Classification changes need three years | A new SOC or area definition enters panel by panel, so transition years use hybrid classifications ([history](https://www.bls.gov/opub/hom/oews/history.htm)) |
| No documented revisions | BLS describes no revision of a published year when later data arrive (inferred from the absence of any revision policy; unverified). Corrections are ad hoc ([notices](https://www.bls.gov/oes/notices/)) |

Practical reading: differences between releases three or more years apart compare non-overlapping samples and are the least distorted; a one-year change mostly reflects the two panels that rotated.

## Breaks by release

Reference year of the estimate. Sources: [Handbook history](https://www.bls.gov/opub/hom/oews/history.htm) and the [FAQ](https://www.bls.gov/oes/oes_ques.htm) unless another link is given.

| Estimates | Break |
|---|---|
| 1988-1995 | Predecessor survey: national employment by 2- and 3-digit SIC industry only, each industry every third year, no wages, no areas. Not comparable. No 1996 estimates |
| 1997-1998 | First estimates. OEWS-specific occupation codes; SIC industries; fourth-quarter reference (October, November or December payroll); about 400,000 establishments per year |
| 1999 | 2000 SOC adopted (all 2000 SOC occupations covered only from 2004) |
| 2002 | SIC to 2002 NAICS; semiannual panels of about 200,000 with reference dates May 12 and November 12 |
| 2003-2004 | Estimates published twice a year (May and November) |
| 2004 | Residual ("all other") occupations first published |
| May 2005 | Annual publication resumes; metropolitan areas redefined on the 2000 census (334 metros before) |
| May 2006 | Nonmetropolitan areas first published |
| May 2008 | 2007 NAICS |
| May 2009 | National estimates by ownership added |
| May 2010-2011 | Hybrid 2000/2010 SOC with OEWS-only combined occupations; TVA added to federal coverage (2010) |
| May 2012 | 2010 SOC complete; 2012 NAICS; national estimates for minor groups and broad occupations added |
| May 2014 | Local-government gambling establishments and casino hotels moved from industry 9993 to NAICS 7132 and 72112 |
| May 2015 | Areas redefined on the 2010 census: 394 metros, 38 metropolitan divisions, 167 nonmetro areas (before: 380, 34, 172) |
| May 2017 | 2017 NAICS; 21 detailed 2010 SOC occupations replaced by 10 aggregations and some 4/5-digit industries no longer published ([notice](https://www.bls.gov/oes/notices/2017/changes_2017.htm)); some establishments reclassified from out-of-scope NAICS 814 into 624120; sample reduced from about 200,000 per panel; industry-specific survey forms eliminated from the November 2017 panel |
| May 2018 | Metropolitan divisions no longer published; nonmetro areas combined, 167 to 134 |
| May 2019-2020 | Hybrid 2010/2018 SOC: 4 of 6 panels on the 2010 SOC in May 2019, 2 of 6 in May 2020 ([implementation page](https://www.bls.gov/oes/soc_2018.htm), [hybrid structure workbook](https://www.bls.gov/oes/oes_2019_hybrid_structure.xlsx)) |
| May 2020-2021 | Response depressed by the COVID-19 pandemic; the pooled design also mutes pandemic effects as of the reference date |
| May 2021 | 2018 SOC complete; MB3 model-based estimation replaces the previous method; wage updating by regression instead of the Employment Cost Index; program renamed from OES to OEWS |
| May 2022 | 2022 NAICS; reported wage rates replace the 12 wage intervals for most private and local-government records (May 2020 and later panels) |
| May 2024 | Areas redefined on the 2020 census (OMB Bulletin 23-01); New England City and Town Areas replaced by county-based MSAs ([notice](https://www.bls.gov/oes/notices/2024/msa-changes.htm)). Colorado estimates published late ([notice](https://www.bls.gov/oes/notices/2025/colorado-may-2024-oews-estimates.htm)) |
| May 2025 | Many percentiles formerly published only as "equal to or greater than" the top wage interval are published as values; state x ownership research estimates begin |

## By classification

**Occupations.** OEWS codes 1997-1998; 2000 SOC 1999 to May 2009; hybrid May 2010-2011; 2010 SOC May 2012-2018 (with the 2017 aggregations); hybrid May 2019-2020; 2018 SOC from May 2021. Occupations created by a revision have no earlier data (e.g. 15-2051 Data Scientists before May 2021). A stable code does not guarantee a stable definition: 13-1161 Market Research Analysts and Marketing Specialists (2010 SOC) is broader than 19-3021 Market Research Analysts (2000 SOC) ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Official 2010 to 2018 crosswalk: [SOC crosswalks](https://www.bls.gov/soc/2018/crosswalks.htm).

**Industries.** SIC 1997-2001; 2002 NAICS 2002-2007; 2007 NAICS May 2008-2011; 2012 NAICS May 2012-2016; 2017 NAICS May 2017-2021; 2022 NAICS from May 2022. SIC and NAICS differ even for like-named industries because auxiliary establishments (warehouses, headquarters) moved to their own industries. OEWS-specific industry combinations change with each revision.

**Areas.** Major redefinitions in May 2005, May 2015 and May 2024, with smaller OMB updates in between. "Even if a given metropolitan area is present under both sets of definitions, data for that area may not be directly comparable before and after the revision" ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Nonmetro areas are redrawn whenever metros change, since they are the remainder of each state, and their OEWS numbers are not guaranteed stable. The OMB bulletin used in each year between 2015 and 2022 was not checked individually (unverified); May 2023 used Bulletin 17-01 ([technical notes, May 2023](https://www.bls.gov/oes/2023/may/oes_tec.htm)).

**Method.** Pre-May 2021 and MB3 estimates are not comparable. BLS recomputed May 2015 to May 2020 under MB3 as separate research files, one all-data file and one state x industry file per year ([MB3 estimates](https://www.bls.gov/oes/oes-mb3-methods.htm)). The official files for those years remain on the old method.

## Consequences for the clean tables

- `year` is a vintage label. Keys that look identical across years (`geo_area`, `occupation_code`, `industry_code`) can denote different populations.
- Names (`geo_name`, `occupation_name`, `industry_name`) are stored per year as of the release that produced the row, so a renamed area or occupation shows both names across years.
- `hourly_wages_top_coded` / `annual_wages_top_coded` change meaning with the threshold of the release and with the May 2025 publication change (several thousand flagged rows a year through 2024, a few hundred in 2025); see [suppression_and_top_coding.md](suppression_and_top_coding.md).
- Rows change at the dated breaks, not only values: `occupation_level` 1 and 2 (minor and broad groups) exist from 2012, `geo_type = 'metro_division'` through 2017, 490 to 500 industry codes before 2017 against 444 from 2022, and from 2017 OEWS combinations of 4-digit industries (`3250A1`).
- May 2015 to May 2020 in the lake are the official estimates on the pre-MB3 method. The MB3 research recomputations of those years are not fetched, so the method break at May 2021 is in the tables.
- BLS re-posts every year's workbook at each release, and a build replaces every year it finds, so a correction BLS makes to a past year is picked up; the superseded rows remain only in earlier DuckLake snapshots.
