# QCEW identifiers and classifications

How a QCEW row is identified and what each code system means. Field types and presence are in the [data dictionary](qcew_data_dictionary.md); how the codes change over time is in [comparability_over_time.md](comparability_over_time.md). External facts were checked against the linked BLS pages on 2026-11-09.

## Row key

QCEW bulk files carry no series identifier. A row is a "macro cell" identified by seven columns:

`area_fips`, `own_code`, `industry_code`, `agglvl_code`, `size_code`, `year`, `qtr`

- The key is unique within one yearly file (observed on the profiled files; no constraint enforces it in the lake). Measured on the 2024 and 2025 files in the lake (2026-11-10): (`year`, `qtr`, `area_fips`, `own_code`, `industry_code`) alone is unique, each such key has one `agglvl_code`, and the annual key set equals the quarterly one (2025 annual lacks only the MSA industry levels).
- `agglvl_code` is implied by the other three dimension columns: it names the kind of area, the depth of the industry code and whether the row is by ownership. It adds no information but is the cheapest filter.
- `size_code` is always `0` in the singlefiles, so in the lake it is a constant.
- `qtr` is `1`-`4` in `qcew_qtrly_singlefile` and `A` in `qcew_annual_singlefile`. There is no month column: the three months of a quarter are the columns `month1_emplvl` to `month3_emplvl`.
- The quarterly file carries a row for every quarter of a key that exists in any quarter of the year; quarters in which the cell does not exist are `-` rows (see [disclosure_and_suppression.md](disclosure_and_suppression.md)).

Rows at different aggregation levels and rollup ownerships overlap. Any sum must fix `agglvl_code` (and with it the ownership and industry depth).

## Area: `area_fips`

Five characters, not always numeric. Structure per the [QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm) and [area titles](https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm):

| Pattern | Meaning | Notes |
|---|---|---|
| `US000` | U.S. total | Excludes Puerto Rico and the Virgin Islands, like every national aggregation ([agglvl titles, note b](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm)) |
| `USCMS` | All U.S. CSAs combined (CMSAs in pre-2004 delineations) | `agglvl_code` 92 |
| `USMSA` | All U.S. MSAs combined | `agglvl_code` 91 |
| `USNMS` | All U.S. counties outside MSAs | `agglvl_code` 93 |
| `SS000` | Statewide, `SS` = state FIPS | Includes `72` Puerto Rico and `78` Virgin Islands |
| `SSCCC` | County or county equivalent (state FIPS + county FIPS) | Independent cities, Alaska boroughs and census areas, Connecticut planning regions from 2024 |
| `SS999` | Unknown or undefined location within the state | Establishments that could not be assigned to a county. Part of the state total, absent from any county, MSA or CSA |
| `Cxxxx` | Metropolitan or micropolitan statistical area: `C` + the first four digits of the five-digit Census/OMB CBSA code | Miami CBSA 33100 is `C3310`. The same shape serves MSAs (`agglvl_code` 40-48) and MicroSAs (`agglvl_code` 80) |
| `CxxxA` | Two MicroSAs whose CBSA code does not end in zero | `C257A` Henderson, KY (25775) and `C368A` Ottawa, IL (36837) |
| `CSxxx` | Combined statistical area: `CS` + three-digit CSA code | `agglvl_code` 30 |
| `Mxxxx`, `CMSxx` | Pre-2004 MSA and CMSA codes | Only in the SIC-based files, which are not in the lake ([pre-2004 MSA codes](https://www.bls.gov/cew/classifications/areas/pre-2004-msa-codes.htm)) |

Consequences:

- A QCEW MSA code is not a CBSA code. Convert with `'C' || substr(cbsa, 1, 4)`, valid only for CBSA codes ending in `0` plus the two `A` exceptions.
- Metropolitan Divisions are not published (none in the area title list, checked 2026-11-09). A multi-state MSA is one row with no state prefix.
- The county set behind a `Cxxxx` code depends on the data year (three delineation vintages), and Connecticut county codes change in 2024. See [comparability_over_time.md](comparability_over_time.md#geography).
- Counts: 4,451 distinct areas in the 2026 Q1 file, 4,343 in 1990 (project profiling, 2026-11-07). `qcew_area_titles` has 4,649 rows because it also lists codes not present in every year.
- BLS publishes a [county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm) with one sheet per delineation vintage. It is not in the lake.

## Ownership: `own_code`

From the [ownership titles](https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm):

| Code | Title | Kind |
|---|---|---|
| `0` | Total Covered | Rollup of 1, 2, 3, 5 |
| `1` | Federal Government | Leaf |
| `2` | State Government | Leaf |
| `3` | Local Government | Leaf |
| `4` | International Government | Not published separately after 1994; included in private from 1995; no NAICS-coded data, so not expected in the lake |
| `5` | Private | Leaf |
| `8` | Total Government | Rollup of 1, 2, 3 (`agglvl_code` 95, 96) |
| `9` | Total U.I. Covered (Excludes Federal Government) | Rollup of 2, 3, 5 (`agglvl_code` 94) |

Ownership is independent of industry. Government-owned establishments are classified by ownership in `own_code` and separately by industry; `industry_code` `1028` / `92` (public administration) is only the part of government whose activity is public administration. Whether government schools and hospitals are always coded to NAICS 61 and 62 under `own_code` 2 or 3 was not confirmed on the pages read (unverified, though the Oregon note below implies it: BLS moved public universities between ownerships and states "the industry classification for these institutions has not changed", [Q&A 12](https://www.bls.gov/cew/questions-and-answers.htm)).

Total government employment is `own_code` 8 or the sum of 1, 2 and 3 at the same level. It is not `industry_code` 1028.

## Industry: `industry_code`

Up to six characters, a mix of BLS rollup codes and NAICS codes ([industry titles](https://www.bls.gov/cew/classifications/industry/industry-titles.htm), [high-level crosswalk](https://www.bls.gov/cew/classifications/industry/high-level-industries.htm)):

| Level | Codes | `agglvl_code` last digit |
|---|---|---|
| Total, all industries | `10` | 0 (all ownerships) or 1 (by ownership) |
| Domain | `101` goods-producing, `102` service-providing | 2 |
| Supersector (BLS grouping) | `1011`-`1029` | 3 |
| NAICS sector | two digits, or the hyphenated ranges `31-33`, `44-45`, `48-49` | 4 |
| NAICS 3- to 6-digit | plain digits | 5, 6, 7, 8 |

Supersector to NAICS sector mapping:

| Supersector | Title | NAICS sectors |
|---|---|---|
| `1011` | Natural resources and mining | 11, 21 |
| `1012` | Construction | 23 |
| `1013` | Manufacturing | 31-33 |
| `1021` | Trade, transportation, and utilities | 22, 42, 44-45, 48-49 |
| `1022` | Information | 51 |
| `1023` | Financial activities | 52, 53 |
| `1024` | Professional and business services | 54, 55, 56 |
| `1025` | Education and health services | 61, 62 |
| `1026` | Leisure and hospitality | 71, 72 |
| `1027` | Other services | 81 |
| `1028` | Public administration | 92 |
| `1029` | Unclassified | 99 |

`101` = 1011 + 1012 + 1013; `102` = the rest.

QCEW departures from standard NAICS ([BLS and QCEW NAICS differences](https://www.bls.gov/cew/additional-resources/bls-and-qcew-naics-differences.htm)):

- `238xx1` and `238xx2` split each NAICS 238 specialty-trade industry into residential and nonresidential where NAICS has a single code ending in `0`.
- `999999` (sector `99`, supersector `1029`) is an active establishment whose activity is unknown. It is a real part of every total.
- Three NAICS 2022 codes never occur: 112130 and 541120 are not used in the United States, and 517122 is not used by BLS (such establishments go to 449210).
- Hyphenated sectors are written with underscores in BLS slice URLs (`31_33`), never in the data.

The NAICS vintage depends on the data year and history is not recoded: see [comparability_over_time.md](comparability_over_time.md#industry-classification). 2,159 distinct codes occur in the 2026 Q1 file; `qcew_industry_titles` lists 2,677 because it spans vintages. BLS also publishes a [NAICS hierarchy crosswalk](https://www.bls.gov/cew/classifications/industry/qcew-naics-hierarchy-crosswalk.htm) (six-digit code to each parent level, per NAICS version); it is not in the lake.

## Aggregation level: `agglvl_code`

All 56 codes, from the [aggregation level titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm). "By ownership" means one row per `own_code`; the `x0` levels are `own_code` 0 and `industry_code` 10.

| Codes | Area | Detail (in code order) | In singlefile |
|---|---|---|---|
| `10` | National | Total covered | Yes |
| `11`-`18` | National | By ownership: total, domain, supersector, NAICS sector, NAICS 3, 4, 5, 6-digit | Yes |
| `21`-`28` | National | Private, by establishment size class: total, domain, supersector, sector, NAICS 3-6 | No (`by_size` file only) |
| `30` | CSA (CMSA before 2004 delineations) | Total covered | Yes |
| `40` | MSA | Total covered | Yes |
| `41` | MSA | Total, by ownership | Yes; all `-` from 2025 Q3 |
| `42`-`48` | MSA | Private only: domain, supersector, sector, NAICS 3-6 | Yes; all `-` from 2025 Q3 |
| `50` | State | Total covered | Yes |
| `51`-`58` | State | By ownership: total, domain, supersector, sector, NAICS 3-6 | Yes |
| `61`-`64` | State | Private, by size class: total, domain, supersector, sector | No (`by_size` file only) |
| `70` | County | Total covered | Yes |
| `71`-`78` | County | By ownership: total, domain, supersector, sector, NAICS 3-6 | Yes |
| `80` | MicroSA | Total covered | Yes |
| `91` | `USMSA` | Total, all U.S. MSAs | Yes |
| `92` | `USCMS` | Total, all U.S. CSAs (or CMSAs) | Yes |
| `93` | `USNMS` | Total, all U.S. non-MSA counties | Yes |
| `94` | `US000` | Total U.I. covered (`own_code` 9) | Yes |
| `95` | `US000` | Total government (`own_code` 8) | Yes |
| `96` | State | Total government, by state (`own_code` 8) | Yes |

Notes:

- National levels (10-28, 91-95) exclude Puerto Rico and the Virgin Islands. Measured on 2025 Q4: the 50 states and DC sum exactly to `US000`, `USMSA` + `USNMS` = `US000`, and the 393 MSA rows sum to `USMSA` plus the 6 Puerto Rico MSAs.
- The length of `industry_code` does not give its level (`10` total and `11` sector, `101` domain and `111` NAICS 3-digit, `1011` supersector and `1111` NAICS 4-digit); the last digit of `agglvl_code` does.
- MSA industry detail was only ever published for private ownership. CSAs and MicroSAs have totals only.
- 36 distinct levels occur in the 2026 Q1 singlefile (56 minus the 12 size levels and the 8 MSA detail levels) and 44 in 1990 (project profiling, 2026-11-07). The 2025 quarterly file still carries levels 41-48 as placeholder rows.
- "Supersector" here is the BLS grouping above; "sector" is the 20 NAICS sectors.

## Establishment size: `size_code`

Constant `0` (all sizes) in the lake. The classes `1`-`9` (fewer than 5, 5-9, 10-19, 20-49, 50-99, 100-249, 250-499, 500-999, 1,000 or more employees) exist only in the uncollected `q1_by_size` files: first quarter only, private ownership only, national to six-digit NAICS and state to sector. Size is by establishment, not firm, and is set by March employment ([size data information](https://www.bls.gov/cew/classifications/size/size-data-info.htm), [size titles](https://www.bls.gov/cew/classifications/size/size-titles.htm)). Firm-size statistics are a [Business Employment Dynamics](https://www.bls.gov/bdm/) product, not QCEW.

## Title tables

The five `qcew_*_titles` tables are plain code-to-title lookups joined on `area_fips`, `industry_code`, `own_code`, `size_code` and `agglvl_code`.

- They are the current BLS lists, not per-year lists. A left join from data to titles is required; an inner join silently drops rows whose code has no current title. Every area, industry, ownership and aggregation-level code of the 2024 and 2025 files has exactly one title row (measured 2026-11-10); which historic codes are missing was not measured (unverified). BLS keeps [old (pre-2013) area titles](https://www.bls.gov/cew/classifications/areas/old-area-titles.htm) on a separate page.
- `qcew_area_titles` keeps some legacy rows (both Dade `12025` and Miami-Dade `12086`), so a title existing does not mean the code is current.
- `industry_title` repeats the code (`10 Total, all industries`; NAICS codes as `NAICS 445 Food and beverage retailers`), and `area_title` carries the area type as a suffix (`California -- Statewide`, `Abilene, TX MSA`, `Aberdeen, SD MicroSA`, `Abilene-Sweetwater, TX CSA`, `Unknown Or Undefined, Alabama`). Titles of codes that exist only in an older NAICS version carry a vintage prefix (`NAICS02`, `NAICS07`, `NAICS12` or `NAICS17`; 519 of the 2,677 rows of the title CSV on 2026-11-09).

## LABSTAT `EN` series IDs (not in the lake)

BLS also exposes a subset of QCEW as time series in its LABSTAT database `EN`, reachable through the [BLS API](https://www.bls.gov/developers/) and data tools. These IDs appear in BLS tools and third-party sources, so the mapping to lake columns is recorded here ([series ID formats](https://www.bls.gov/help/hlpforma.htm#EN)):

| Positions | Part | Lake equivalent |
|---|---|---|
| 1-2 | `EN` | none |
| 3 | Seasonal code, always `U` (QCEW is never seasonally adjusted) | none |
| 4-8 | Area | `area_fips` |
| 9 | Data type: `1` all employees, `2` establishments, `3` total wages (in thousands), `4` average weekly wage, `5` average annual pay | Chooses the measure column |
| 10 | Size | `size_code` |
| 11 | Ownership | `own_code` |
| 12-17 | Industry, variable length (2-6 characters) | `industry_code` |

Example: `ENU0401310510` is Maricopa County, AZ (`04013`), all employees, all sizes, private, industry `10`. Differences from the lake: employment is monthly (`M01`-`M12`, `M13` annual average), other measures quarterly (`Q01`-`Q04`, `Q05` annual), total wages are in thousands of dollars where the files are in dollars, and suppressed values are footnoted `ND`. `EN` starts in 2001 and holds a small subset of the cells in the files (BLS: less than 10% of QCEW data, per [data availability](https://www.bls.gov/cew/about-data/data-availability.htm) as read by the project; project probes found national detail, state to about NAICS three-digit and county to supersector). The retired bulk copy of `EN` and why it is not a source are covered in the [sourcing file](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md).

## References

| Document | What it covers |
|---|---|
| [QCEW area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm) | Area code construction, MSA delineation vintages, Connecticut |
| [QCEW area titles](https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm) | Full area code list |
| [County-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm) | County membership of MSAs, MicroSAs and CSAs per vintage |
| [Ownership titles](https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm) | `own_code` list, international government note |
| [Industry titles](https://www.bls.gov/cew/classifications/industry/industry-titles.htm) | `industry_code` list and NAICS version by period |
| [High-level industries and crosswalk](https://www.bls.gov/cew/classifications/industry/high-level-industries.htm) | Domain and supersector definitions |
| [BLS and QCEW NAICS differences](https://www.bls.gov/cew/additional-resources/bls-and-qcew-naics-differences.htm) | 238 residential split, 999999, unused codes |
| [Aggregation level titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm) | All 56 `agglvl_code` values and notes |
| [Size data information](https://www.bls.gov/cew/classifications/size/size-data-info.htm) | Size class rules |
| [Series ID formats: EN](https://www.bls.gov/help/hlpforma.htm#EN) | LABSTAT `EN` series ID layout |
