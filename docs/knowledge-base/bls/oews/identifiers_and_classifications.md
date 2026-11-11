# OEWS identifiers and classifications

How OEWS codes are built, what each level of the industry and occupation hierarchies contains, and how the `time.series` codes in the lake correspond to the fields of the BLS workbooks. Counts are for release `2025A01` (May 2025) and were read from the `time.series` tables of the lake unless a source is linked or the workbooks are named; the clean tables, built from the workbooks, have more occupation rows (see the last section). Field definitions are in the [raw](oews_data_dictionary.md) and [clean](oews_clean_data_dictionary.md) data dictionaries; this file does not repeat them.

## `series_id`

25 characters, fixed positions ([`oe.txt`](https://download.bls.gov/pub/time.series/oe/oe.txt) gives the same components but states a length of 30, which is the padded width of the file column).

| Position (1-based) | Length | Component | Values |
|---|---:|---|---|
| 1-2 | 2 | Survey | `OE` |
| 3 | 1 | `seasonal` | `U` only. OEWS is never seasonally adjusted |
| 4 | 1 | `areatype_code` | `N` national, `S` state, `M` metropolitan or nonmetropolitan area |
| 5-11 | 7 | `area_code` | See [Areas](#areas) |
| 12-17 | 6 | `industry_code` | See [Industries](#industries-and-ownership) |
| 18-23 | 6 | `occupation_code` | See [Occupations](#occupations) |
| 24-25 | 2 | `datatype_code` | `01`-`17`, see [`oe.datatype`](https://download.bls.gov/pub/time.series/oe/oe.datatype) |

Example: `OEUM001018000000000000001` = not seasonally adjusted, area type M, area `0010180` (Abilene, TX), industry `000000`, occupation `000000`, datatype `01` (employment).

Which dimensions vary depends on the area type:

| `areatype_code` | Series | Areas | Industries | Occupation codes | Datatypes |
|---|---:|---:|---:|---:|---|
| `N` | 2,017,155 | 1 | 444 | 1,104 | `01`-`15` |
| `S` | 635,936 | 54 | 1 (`000000`) | 852 | `01`-`17` |
| `M` | 3,370,879 | 528 | 1 (`000000`) | 847 (773 in nonmetro areas) | `01`-`17` |

The `period` of every observation is `A01` (annual, May reference) and the release id in `oews.release` is `<year>A01`.

## Areas

| Kind | `area_code` | Count | Notes |
|---|---|---:|---|
| Nation | `0000000` | 1 | |
| State | state FIPS + `00000` | 54 | 50 states, DC `11`, Guam `66`, Puerto Rico `72`, Virgin Islands `78` |
| Metropolitan statistical area | `00` + 5-digit CBSA code | 393 | OMB Bulletin 23-01 MSAs (387 in the states and DC, 6 in Puerto Rico, per the [bulletin](https://www.bls.gov/bls/omb-bulletin-23-01-revised-delineations-of-metropolitan-statistical-areas.pdf)). No metropolitan divisions, micropolitan areas or combined statistical areas |
| Nonmetropolitan area | state FIPS + 5-digit OEWS number | 135 | "Specific to the OEWS program"; they "cover all counties that are not part of an OMB-defined metropolitan area" ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)). The number has no meaning outside OEWS |

- Area type `M` covers both metros and nonmetros. The only reliable discriminator is the `00` prefix (no state FIPS is `00`). The name is not reliable: `3900002` is "North Northeastern Ohio nonmetropolitan area (noncontiguous)".
- A metro is listed once, under a primary state in `oews.area.state_code`. Its real state set is the hyphen-separated postal codes after the last `, ` of the area name (`New York-Newark-Jersey City, NY-NJ`); 43 of 393 metros span more than one state. Rolling metros up by `state_code` is wrong (it gives New Jersey 471,190 jobs against the state row's 4,285,720).
- Metros and nonmetros of a state together cover the state's counties, but their employment does not sum to the state row (independent rounding and suppression, and cross-state metros).
- County composition is not in the lake. BLS publishes it per release as a workbook linked from the [area definitions page](https://www.bls.gov/oes/current/msa_def.htm). In Connecticut the components are planning regions, not the former counties.
- Delineations change between years under the same code; see [comparability_over_time.md](comparability_over_time.md).

## Industries and ownership

Industry detail exists only for area type `N`. The code is a 6-character OEWS code built on 2022 NAICS, not a NAICS code ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)):

| Form | Example | Meaning |
|---|---|---|
| `000000` | | All industries, all ownerships |
| `000001` | | Cross-industry, private ownership only |
| `NN--MM` | `31--34`, `44--46`, `48--50`, `11--12` | A NAICS sector, written as a half-open range of 2-digit codes (`31--34` = sectors 31, 32, 33). The same strings are the `sector_code` values |
| NAICS digits + zeros | `611000`, `113300`, `221111` | 3-, 4-, 5- or 6-digit NAICS, right-padded with zeros |
| `611xx2` / `xx3` / `xx5`, `622xx2` / `xx3` / `xx5` | `611002`, `611003`, `611005` | Ownership split of an education (611) or hospital (622) industry: last digit `2` state government, `3` local government, `5` private |
| `999xxx`, `99-100` | below | Government by ownership (OEWS designation) |

OEWS "classifies most government establishments based on ownership rather than primary activity and therefore does not use NAICS sector 92". Federal, state and local government are OEWS industries 9991, 9992 and 9993. State and local schools and hospitals, and local-government gambling establishments and casino hotels, are instead counted in their NAICS industries with private establishments; the Postal Service is NAICS 491100 ([concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)). This produces two families of government codes:

| Code | `display_level` | Content |
|---|---:|---|
| `999001` | 1 | Federal, state and local government including state and local schools and hospitals and USPS (the complement of `000001`) |
| `999101` | 2 | Federal government including USPS |
| `999201` | 2 | State government including schools and hospitals |
| `999301` | 2 | Local government including schools and hospitals |
| `99-100` | 2 | Sector 99: government excluding state and local schools and hospitals and USPS |
| `999000` | 3 | Same content as `99-100`, at the 3-digit level |
| `999100` | 4 | Federal executive branch |
| `999200` | 4 | State government excluding schools and hospitals |
| `999300` | 4 | Local government excluding schools and hospitals |

Hierarchy (`oews.industry.display_level`; the clean tables' `industry_level` is derived from the workbook's codes and equals it for all 444 codes), with All Occupations employment per level for May 2025:

| Level | Codes | Content | Sum of All Occupations employment | Additive? |
|---:|---:|---|---:|---|
| 0 | 1 | `000000` | 155,495,730 | Total |
| 1 | 2 | `000001`, `999001` | 155,495,730 | Yes, a complete partition by ownership |
| 2 | 23 | 20 sectors incl. `99-100`, plus `999101`/`999201`/`999301` | 178,209,430 | Only after dropping the three `9991x1` codes, which overlap sectors 48-49, 61, 62 and 99 (then total + 10 from rounding) |
| 3 | 85 | 3-digit NAICS plus `999000` | 155,495,830 | Yes, to within rounding (+100) |
| 4 | 247 | 4-digit NAICS and OEWS combinations, `999100`/`200`/`300`, 6 ownership splits of 611 and 622 | 167,342,780 | No. Partial, and ownership splits overlap their NAICS siblings |
| 5 | 86 | 62 selected 5/6-digit NAICS and 24 ownership splits of 6111-6117 and 6221-6223 | 49,725,940 | No. Partial and overlapping |

To sum levels 4 or 5, first drop codes starting `611` or `622` whose last digit is `2`, `3` or `5`; the result is still partial. The parent sector of any industry is `sector_code` (from `oews.series`, 1:1 with `industry_code`); there is no parent pointer for intermediate levels other than the NAICS digits themselves.

## Occupations

`occupation_code` is the 6-digit code without the hyphen. The [2018 SOC](https://www.bls.gov/soc/2018/home.htm) has 867 detailed occupations in 459 broad occupations, 98 minor groups and 23 major groups ([FAQ](https://www.bls.gov/oes/oes_ques.htm)); OEWS publishes about 830 categories in 22 major groups because it omits major group 55 and "continues to aggregate some occupations to the 2018 SOC broad occupation level or as OEWS-specific combinations of detailed occupations" ([FAQ](https://www.bls.gov/oes/oes_ques.htm)). Consequences:

- A code in the lake may be a SOC detailed occupation (`151252`), a SOC broad occupation published as if detailed (`131020` Buyers and Purchasing Agents), or an OEWS-specific combination that is in no SOC list. The per-release [occupation definitions workbook](https://www.bls.gov/oes/oes_doc.htm) lists them.
- SOC structure by digits: `XX0000` major group, `XXX000` (or `XXXX00`) minor group, `XXXXX0` broad occupation, otherwise detailed. The digits alone do not tell the published level, because of the aggregations above; use `display_level`.

Hierarchy in `time.series` (`oews.occupation.display_level`). The clean tables' `occupation_level` uses the same four values but is read from the workbook's `O_GROUP`, which also lists the single-occupation groups: May 2025 has 23 codes at level 0, 94 at level 1, 447 at level 2 and 830 at level 3, 1,394 in all (see the last section):

| Level | Codes | Content | Additive? |
|---:|---:|---|---|
| 0 | 23 | `000000` All Occupations and the 22 major groups | Major groups partition the total (exclude `000000` first) |
| 1 | 88 | Published minor groups. 11 carry the code of their only broad occupation (`195010`, `351010`, `371010`, `373010`, `396010`, `411010`, `414010`, `436010`, `473010`, `515110`, `531040`) | Partial |
| 2 | 163 | Broad occupations that have more than one published detailed occupation | Partial |
| 3 | 830 | Detailed level. 7 are broad occupations published without detail (`131020`, `132020`, `292010`, `311120`, `397010`, `474090`, `512090`) | The only other complete partition by definition, but published rows do not sum to their group (see below) |

1 + 22 + 88 + 163 + 830 = 1,104. Even level 3 does not sum to the totals in practice: "major group and 'all occupations' employment estimates may exceed the sum of the employment estimates for the available detailed occupations" because unreleased occupations are in the totals ([FAQ](https://www.bls.gov/oes/oes_ques.htm)).

The display level is not the workbook's `O_GROUP` (below): the workbook labels an aggregated broad occupation both `broad` and `detailed`; `time.series` and the clean tables have it once, as detailed.

## Correspondence with the BLS workbooks

The yearly all-data workbooks ([data tables](https://www.bls.gov/oes/tables.htm); raw tables `oews.oesm<YY>all`) use different codes from `time.series`. The clean tables are built from the workbooks and carry the `time.series` codes, by the rules in the last column (`dd_clean/bls/_oews.py`; reasons in the [clean schema](../../../dev/oews-clean-schema.md), section 5). The rules were checked against `time.series` for May 2025: the same 444 industry codes, and every `time.series` key with the same level and sector.

| Concept | `time.series` | Workbook | Workbook -> clean column |
|---|---|---|---|
| Area | `area_code` 7 chars | `AREA`: `99` U.S., 2-digit state FIPS, 5-digit MSA or division code, 7-char OEWS nonmetro code | `geo_area`: `0000000`; FIPS + `00000`; `00` + code; as written |
| Area type | `areatype_code` `N`/`S`/`M` | `AREA_TYPE`: 1 U.S., 2 state, 3 territory, 4 MSA, 5 metropolitan division (through 2017), 6 nonmetropolitan area | `geo_type`: `national`; `state` (2 and 3); `metro`; `metro_division`; `nonmetro` |
| Primary state | `oews.series.state_code` (FIPS) | `PRIM_STATE` (postal code, `US` for the nation; from 2020) | Not carried |
| Industry | `industry_code` 6 chars | `NAICS` + `NAICS_TITLE`: `000000`, a sector (`11`, `31-33`, `99`), or 6 characters, from 2017 also OEWS combinations (`3250A1`) | `industry_code`: a sector becomes its range (`11--12`, `31--34`, `99-100`); an ownership split (below) takes `OWN_CODE` as its last character; anything else is `NAICS` |
| Industry level | `oews.industry.display_level` | `I_GROUP` (from 2017): cross-industry, sector, 3-digit ... 6-digit, and with `, ownership` (splits named so from 2019) | `industry_level`, from the shape of `NAICS`, not from `I_GROUP`: sector 2; ending `000` 3; ending `00` or holding a letter 4; else 5; a split one more than its industry |
| Ownership | Folded into `industry_code` | `OWN_CODE`: 1 federal, 2 state, 3 local, 5 private, and combinations (123, 235, 35, 57, 58, 59, 1235) | Read only for the splits: `NAICS` starting 611 or 622 with `OWN_CODE` 2, 3 or 5. Elsewhere it describes the industry's scope and drifts (2012 writes 5 for 1235; null on 1,154 rows of `999000` in 2016) |
| Sector | `oews.series.sector_code`, `oews.sector` | The sector's own row | `sector_code` from the first two characters of `NAICS`; `sector_name` the sector row's title |
| Occupation | `occupation_code` without hyphen | `OCC_CODE` with hyphen | `occupation_code`: hyphen removed |
| Occupation level | `oews.occupation.display_level` | `O_GROUP`: total, major, minor, broad, detailed (`detail` 2012-2015; blank on detailed rows in 2011) | `occupation_level`: total and major 0, minor 1, broad 2, detailed 3 |
| Measures | `datatype_code` 01-17 | `TOT_EMP`, `EMP_PRSE`, `H_MEAN`, `A_MEAN`, `MEAN_PRSE`, `H_PCT10` ... `A_PCT90`, `JOBS_1000`, `LOC_QUOTIENT` | The 17 measure columns ([clean data dictionary](oews_clean_data_dictionary.md)) |
| Workbook only | none | `PCT_TOTAL` (occupation's share of industry employment), `PCT_RPT` (share of establishments reporting the occupation, from 2021), `ANNUAL` / `HOURLY` (only that unit released) | Not carried |
| Missing value | null `value` + footnote 4, 5, 8 | `*` wage not available, `**` employment not available, `#` top-coded, `~` under 0.5% (in `PCT_RPT`) | Null; `#` also sets `hourly_wages_top_coded` / `annual_wages_top_coded` |

Differences that remain between the two for one release (May 2025):

- The workbook lists a broad or minor group that holds a single detailed occupation as a row of its own (290 codes); `time.series` publishes only the detailed code. For 11 minor groups `time.series` publishes the minor group under its only broad group's code at level 1 (`195010`); in the workbook that code is the broad group (level 2) and the minor group is `195000`.
- The workbook repeats a row under each group it belongs to (an occupation that is `broad` and `detailed`, an industry that is `3-digit` and `4-digit`); the clean tables hold it once, at the detailed level.
- The workbook has the nonmetro areas `6600001` (Guam) and `7800001` (Virgin Islands), from 2021.
- Names differ in wording: `U.S.` against `National`, `Utilities` against `Sector 22 - Utilities`, and unabbreviated occupation names.
