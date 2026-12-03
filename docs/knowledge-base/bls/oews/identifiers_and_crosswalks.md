# OEWS identifiers and crosswalks

How to decode each OEWS code and what it joins to. Workbook = `oesm<YY>all` (May 2011-2025); `time.series` =
`series`, `area`, `industry`, `occupation` (May 2025 only). Figures are May 2025 unless a year is given.

## Areas

| Workbook `area_type` | Workbook `area` | `time.series` `area_code` | Joins to |
|---|---|---|---|
| 1 U.S. | `99` | `0000000` (`N`) | QCEW `US000` |
| 2 state, 3 territory | FIPS | FIPS + `00000` (`S`) | QCEW FIPS + `000`, SAE `state_code`; not Guam `66` |
| 4 metro (393) | 5-digit CBSA | `00` + CBSA (`M`) | QCEW `'C' \|\| left(cbsa, 4)`, SAE `area_code` |
| 5 division (2011-2017) | 5 digits | none | SAE `area_code` (23 of 38 in 2017); not QCEW. Each sits inside a metro |
| 6 nonmetro (137) | FIPS + `00001`-`00011` | as written (`M`); no `66`, `78` | Nothing outside OEWS |

- Under `time.series` type `M`, metro codes start `00`; only nonmetro names contain `nonmetropolitan`.
- A metro's states are the postal codes after the last `, ` of its name (`Kansas City, MO-KS`; 43 of 393).
  `area.state_code`, `prim_state` (2020+) hold one: summing metros by them gives NJ 471,190 jobs of 4,285,720.
- County membership (all a nonmetro area is) is not in the lake: see the per-release [area definitions][msa].
- New England metros change code in May 2024, none shared: see
  [areas](methodology_and_comparability.md#other-breaks).
- States join QCEW in every May 2011-2025 except Guam (53 of 54, names identical).
- Metro sets match QCEW's from May 2024 only (393 of 393): 350 of 380 codes join in May 2011-2012, 343 of 380
  in 2013-2014 and 373 of 394-396 in 2015-2023 (the 21 New England NECTAs never join). In May 2013-2014 at
  least 22 joined codes cover other counties (41540 Salisbury: OEWS 0.35 of QCEW). CES's metro set matches
  from Jan 2025 ([notice][sae]). County data: aggregate counties by the [Census delineation file][cbsa] of
  the same vintage.

## Industries and ownership

Industry and owner detail exist only on national rows; other areas have `naics` `000000`, `own_code` `1235` (`5` in 2012).

| Workbook `naics` | `time.series` `industry_code` | Meaning |
|---|---|---|
| `000000` / `000001` | same | All industries: all owners / private only |
| `999001`, `999101`/`201`/`301` | same | Government: all / federal / state / local, including USPS, schools and hospitals |
| `99`, `999000` | `99-100`, `999000` | Government without USPS, state/local schools and hospitals |
| `999100`, `999200`, `999300` | same | Federal executive branch; state, local excl. schools, hospitals |
| `11`, `31-33`, `44-45`, ... (19) | `11--12`, `31--34`, `44--46` | NAICS sector (end exclusive) |
| `113300`, `713940`, `722511` | same | NAICS right-padded to 6 with zeros (`113300` = 1133) |
| `3250A1` ... (14, May 2017+) | same | OEWS combination of the 4-digit industries in its title |
| `611xxx`, `622xxx` + `own_code` 2/3/5 | `611002` | State / local / private slice (12 with `5`, 9 with `2`, 9 with `3`) |

- No NAICS 92: USPS (`491100`), state/local schools and hospitals, local gambling and casino hotels are in
  their NAICS industries (and `999x01`), not in `99` ([concepts][concepts]).
- `own_code` (1 federal, 2 state, 3 local, 5 private, sums such as `235`, `1235`) names the owner on the
  611/622 slices (`235` on their all-owner rows). Elsewhere it is the industry's scope and drifts: `58` (sector 62), `59` (48-49); sectors 71,
  72 and `713000`, `713200`, `721000`, `721100`, `721120` go `5` -> `57` in 2014 (`713200`, `721120`: `35` in
  2014 only); `5` for `1235` in 2012; null on 1,154 `999000` rows in 2016. Decode owners from `naics`.
- NAICS and SOC vintage by year: [methodology_code](methodology_and_comparability.md#methodology_code).
- To QCEW (`industry_code` unpadded, sectors `31-33`, owner in `own_code`): keep sectors, strip trailing
  zeros from the rest (`621310` is QCEW's `62131`); a letter code sums
  the industries in its title. QCEW `own_code` 1/2/3 is nearest to `999101`/`999201`/`999301`; not reconciled (unverified).
- Against QCEW of the same year, May 2022-2025 `national_industry` codes join sector 20 of 20, NAICS3 85 of
  85, NAICS4 224 of 241, NAICS5 52 of 52, NAICS6 10 of 10 (NAICS4 227 of 244 in 2017-2021). The misses are
  the letter codes (`3250A1`) and `999100`-`999300`. OEWS `99` and `999000` (government) join QCEW's
  Unclassified `99`/`999` by code: exclude them. May 2011 also misses `722100`, `722200`, `443120` (QCEW 2011
  is on NAICS 2012).

## Occupations

- Workbook `occ_code` is `NN-NNNN` (`15-1252`, total `00-0000`); `time.series` drops the hyphen (`151252`).
- Codes are SOC codes, except OEWS combinations and broad groups published as detailed; the per-release
  [occupation definitions][occ] list them.
- Level is not in the digits: use workbook `o_group` or `time.series` `display_level`. From May 2017 some
  broad codes are also published as detailed and listed twice with identical figures: 6 codes in 2017-2018,
  13 in 2019-2020, 7 from 2021 (`13-1020`, `13-2020`, `29-2010`, `31-1120`, `39-7010`, `47-4090`, `51-2090`).
- The workbook also lists each broad or minor group with a single child; `time.series` does not
  ([clean tables](clean_tables.md#5-series-timeseries-current-release)).
- Nothing is crosswalked across SOC vintages (2019-2020 [hybrid structure][hybrid]); use the
  [SOC crosswalks][soc].
- O*NET-SOC 2019 codes are a 2018 SOC code plus an extension (`11-1011.03`; [structure][onet]): join
  `left(onet, 7)` to `occ_code` from May 2021; several O*NET codes share one SOC code.

## `series_id`

25 characters: `OE`, `U`, `areatype_code` (1), `area_code` (7), `industry_code` (6), `occupation_code` (6),
`datatype_code` (2) ([`oe.txt`][oe] lists the field as 30 wide; every May 2025 id is 25). In May
2025's `oe.series`, `N` has 444 industries and datatypes 01-15; `S` and `M` have only industry
`000000` and datatypes 01-17.

## References

| Source | Used for |
|---|---|
| [OEWS concepts][concepts] | Government classification |
| [Area definitions][msa], [Census delineation files][cbsa] | County membership of areas |
| [Occupation definitions][occ], [SOC crosswalks][soc], [2019 hybrid][hybrid] | Occupation codes |
| [`oe.txt`][oe] | `series_id` layout |
| [SAE delineation notice][sae] | CES metro vintage |
| [O*NET-SOC 2019 structure][onet] | O*NET codes |

[concepts]: https://www.bls.gov/opub/hom/oews/concepts.htm
[msa]: https://www.bls.gov/oes/current/msa_def.htm
[occ]: https://www.bls.gov/oes/oes_doc.htm
[oe]: https://download.bls.gov/pub/time.series/oe/oe.txt
[sae]: https://www.bls.gov/sae/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm
[cbsa]: https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html
[soc]: https://www.bls.gov/soc/2018/crosswalks.htm
[hybrid]: https://www.bls.gov/oes/oes_2019_hybrid_structure.xlsx
[onet]: https://www.onetcenter.org/taxonomy/2019/structure.html
