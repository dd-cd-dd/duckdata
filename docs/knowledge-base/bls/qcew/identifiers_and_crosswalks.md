# QCEW identifiers and crosswalks

How to decode each QCEW code and what it joins to, in the raw files and other datasets. Field types are in the
[data dictionary](qcew_data_dictionary.md); how the codes change between years in
[methodology_and_comparability.md](methodology_and_comparability.md#comparability-over-time); joins of the clean
tables in [clean_tables.md](clean_tables.md#7-using-the-tables). Figures marked "measured" are in
[measured_file_facts.md](measured_file_facts.md).

## Row key

No series id. A row is a cell `(year, qtr, area_fips, own_code, industry_code)`, unique in both single files
(measured); `agglvl_code` follows from the other three and `size_code` is always `0`. `qtr` is `1`-`4`, or `A` in
`annual_singlefile`; the three months of a quarter are columns (`month1_emplvl`..`month3_emplvl`). Rows at
different levels and rollup ownerships overlap: fix `agglvl_code` before summing.

## Areas: `area_fips`

Five characters ([area guide](https://www.bls.gov/cew/classifications/areas/area-guide.htm),
[area titles](https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm)):

| Pattern | Meaning | Levels |
|---|---|---|
| `US000` | The nation: the 50 states and DC, not PR or VI | `10`-`18`, `94`, `95` |
| `USMSA`, `USCMS`, `USNMS` | All U.S. MSAs, all U.S. CSAs, the counties outside MSAs | `91`, `92`, `93` |
| `SS000` | State, DC (`11`), Puerto Rico (`72`), Virgin Islands (`78`) | `50`-`58`, `96` |
| `SSCCC` | County or equivalent; Connecticut planning regions from 2024 | `70`-`78` |
| `SS999` | "Unknown Or Undefined" location within a state: part of the state, in no county, MSA or CSA | `70`-`78` |
| `Cxxxx` | MSA or MicroSA: `C` + the first four digits of the 5-digit CBSA code (Miami 33100 is `C3310`) | MSA `40`-`48`, MicroSA `80` |
| `C257A`, `C368A` | MicroSAs whose CBSA code does not end in 0 (Henderson KY 25775, Ottawa IL 36837) | `80` |
| `CSxxx` | CSA: `CS` + the 3-digit CSA code | `30` |

- No Metropolitan Divisions. A multi-state MSA is one row with no state.
- `area_titles` is the current list (4,649 rows): a code has one title, its current or last, for every year. It
  includes legacy codes (Dade `12025` beside Miami-Dade `12086`) and duplicate names (`Park County, Montana` is
  `30067` and `30901`): join on the code.
- BLS's [county-MSA-CSA crosswalk](https://www.bls.gov/cew/classifications/areas/county-msa-csa-crosswalk.htm)
  (one sheet per delineation) is not in the lake.

## Ownership: `own_code`

[Ownership titles](https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm): `0` total covered;
leaves `1` federal, `2` state, `3` local government, `5` private; rollups `8` total government (1 + 2 + 3, levels
`95`, `96`) and `9` total UI-covered excluding federal (2 + 3 + 5, level `94`); `4` international government is
in private from 1995 and never occurs. Ownership is orthogonal to industry: government reaches NAICS6, and
`industry_code` `92` / `1028` is public administration only, not all of government (measured).

## Industry: `industry_code`

| Level (`agglvl_code` last digit) | Codes |
|---|---|
| Total, all industries (0, or 1 by ownership) | `10` |
| Domain (2) | `101` goods-producing, `102` service-providing |
| Supersector (3) | `1011` natural resources and mining (11, 21), `1012` construction (23), `1013` manufacturing (31-33), `1021` trade, transportation, utilities (22, 42, 44-45, 48-49), `1022` information (51), `1023` financial activities (52, 53), `1024` professional and business services (54-56), `1025` education and health (61, 62), `1026` leisure and hospitality (71, 72), `1027` other services (81), `1028` public administration (92), `1029` unclassified (99). `101` = 1011-1013 |
| Sector (4) | Two digits, or `31-33`, `44-45`, `48-49` (written `31_33` in BLS slice URLs only) |
| NAICS 3- to 6-digit (5-8) | Digits; the parent of a 4- to 6-digit code is the code minus its last character, of a 3-digit code its sector |

Sources: [industry titles](https://www.bls.gov/cew/classifications/industry/industry-titles.htm),
[high-level industries](https://www.bls.gov/cew/classifications/industry/high-level-industries.htm). Code length
does not give the level (`10`/`11`, `101`/`111`, `1011`/`1111`); `agglvl_code` does. QCEW departs from NAICS
([differences](https://www.bls.gov/cew/additional-resources/bls-and-qcew-naics-differences.htm)): 238 specialty
trades split into residential `238xx1` and nonresidential `238xx2`; `999999` unclassified is in every total; 112130,
541120 and 517122 are not used. Do not validate codes against a standard NAICS list.

## Aggregation level: `agglvl_code`

56 codes ([agglvl titles](https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm)); the single
files hold 44 at most:

| Codes | Area | Detail | In the single files |
|---|---|---|---|
| `10` / `11`-`18` | National | Total / by ownership: total, domain, supersector, sector, NAICS3-6 | Yes |
| `21`-`28`, `61`-`64` | National, state | Private by establishment size class | No: a separate first-quarter product (`size_code` 1-9, [size files](https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm), e.g. `https://data.bls.gov/cew/data/api/2026/1/size/1.csv`) |
| `30` | CSA | Total | Yes |
| `40` / `41` / `42`-`48` | MSA | Total / by ownership / private domain to NAICS6 | `41`-`48` to 2025 Q2 |
| `50` / `51`-`58` | State | As national | Yes |
| `70` / `71`-`78` | County | As national | Yes |
| `80` | MicroSA | Total | Yes |
| `91`-`93` | `USMSA`, `USCMS`, `USNMS` | Total | Yes |
| `94`, `95`, `96` | `US000` own 9, `US000` own 8, state own 8 | Industry 10 only | Yes |

## LABSTAT `EN` series

BLS also serves a subset of QCEW as `EN` time series ([format](https://www.bls.gov/help/hlpforma.htm#EN), API
only; the bulk `time.series/en/` is retired, see the
[sourcing file](../../../sourcing/bls/QCEW_quarterly_census_of_employment_and_wages.md)). The id is
`EN` + `U` + area (5) + data type (1 employment, 2 establishments, 3 wages in thousands, 4 average weekly wage, 5
average annual pay) + size + ownership + industry. Values equal the single files: `ENU0600010010` (California
employment) 2026 M01-M03 is 18,095,223 / 18,186,278 / 18,211,770 and 2025 M13 18,210,243, the `06000` own 0
industry 10 row (measured against the [API](https://api.bls.gov/publicAPI/v1/timeseries/data/ENU0600010010)).

## Relationships to other datasets

QCEW is the near-universe the other programs are built on ([overview](https://www.bls.gov/cew/overview.htm),
[concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)): the CES sampling frame and March benchmark, the SAE
benchmark, the OEWS employment benchmark, Business Employment Dynamics (the same microdata, linked), LAUS inputs and
BEA wages. It has no occupations, no employer identifiers and nothing below the county.

| Dataset | Join | Caveats |
|---|---|---|
| [CES national](../ces/README.md) | Date only: QCEW quarter month k is CES `date = date + interval (k - 1) month`, not seasonally adjusted | CES is a sample in thousands, excludes agriculture and private households and includes non-covered workers ([CES benchmark](https://www.bls.gov/web/empsit/cesbmart.htm)): March 2025 total nonfarm 157,540 thousand against QCEW 154,686,369, private 133,646 against 131,752,512, government 23,894 against own 1 + 2 + 3 22,933,857 (CES file of 2026-11-10). CES industry codes are 8-digit; QCEW supersectors resemble but do not equal CES's. Detailed industries: CES `naics_text` (`naics_code` for `31-33`, `44-45`, `48-49`) = private `industry_code` matches all 706 CES industries with a `naics_code` every quarter 2022 Q1-2026 Q1 and 619-628 a quarter in 1990-2021, when QCEW was on older NAICS editions and some codes meant other industries (`516` before 2007) (measured 2026-11-16) |
| [SAE](../sae/README.md) | State `SS000`; MSA `'C' \|\| left(area_code, 4)` | Benchmarked to QCEW ([SAE benchmark](https://www.bls.gov/sae/publications/benchmark-article/annual-benchmark-article.htm)). SAE history is on the July 2023 delineations throughout, QCEW on the data year's: MSAs line up from 2024 only. Divisions have no QCEW row. Measured 2026-11-16: states 53 of 53 every year 1990-2025; MSAs 393 of 393 in 2024-2026 Q1, 373 of SAE's 393 a year in 2013-2023 and 344 in 1990-2012 (the unmatched are MicroSAs or later MSAs in QCEW's year, or retired QCEW codes), and about 40 matched codes change counties at each break |
| [OEWS](../oews/README.md) | State FIPS + `000`; MSA: OEWS 5-digit CBSA = `substr(area_fips, 2) \|\| '0'` (393 of 393 May 2025 metros); NAICS: OEWS zero-pads to 6 (`541100`) | OEWS employment is benchmarked to QCEW's May and November months ([technical notes](https://www.bls.gov/oes/current/oes_tec.htm)). OEWS has Guam (`66`), QCEW does not; OEWS's narrower scope and three-year pooling make totals agree only approximately |
| [HMDA](../../ffiec/hmda/README.md) | `county_code` = `area_fips` at county levels; `derived_msa_md` -> `'C' \|\| left(code, 4)` for MSA codes | Geographic context only. HMDA `state_code` is postal, not FIPS. Connecticut planning regions from 2024 in both. Pair with the annual file. Measured 2026-11-16 on the 2018-2025 snapshot LAR: `county_code` matches for at least 99.994% of rows with a county code (97.1-98.9% of all rows; the rest `NA`, Guam `66010`, Valdez-Cordova `02261` in 2020-2021). `derived_msa_md` codes ending in `0` match 380 of 380 in 2024-2025 and 375 of 381 in 2019-2023; QCEW has no divisions, and the rule maps division `47664` to Warrensburg MicroSA `C4766` |
| CPS / LAUS, County Business Patterns, QWI | Not in the lake | Persons by residence, not jobs by workplace; CBP is the week of March 12, excludes most government, uses noise infusion ([concepts](https://www.bls.gov/opub/hom/cew/concepts.htm)) |

Never join on `area_fips` alone (every area has many ownership and industry rows), never treat a `Cxxxx` code as
one area across 2012/2013 or 2023/2024 (1,095 of the 1,272 CBSA and CSA codes of 1990-2026 span more than one
delineation; 41 are an MSA in one and a MicroSA in another), and never equate CES government, QCEW own 8 and
QCEW industry 92.
