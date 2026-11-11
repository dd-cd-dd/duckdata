# OEWS clean tables: analyst-first design

Lens: one table per question an analyst asks, so that a query with no `where` on a "type" column cannot
double count across geographies or ownerships, and no query mixes vintages without seeing a code change.
All counts measured on the lake 2026-11-11 (`lake.raw.bls.oews.oesm11all..oesm25all`, `series`,
`data_1_alldata`); "rows" are distinct keys after the 2017+ repeated rows are merged.

## (a) methodology_code

One code per reference year, a pure function of `year` (the last start year <= `year`); the same function
labels the `time.series` rows (their `year` is 2025, so `M25`). Letter = estimator (`D` design-based, `M`
model-based MB3); digits = first May the bundle applied. Every attribute below is constant within a code.

| Code | May | Estimator, wage ageing | Wage collection; highest publishable percentile | SOC (published codes: all / detailed) | NAICS (codes x owner in national rows) |
|---|---|---|---|---|---|
| `D11` | 2011 | Design-based; ECI | 12 intervals; under $90.00/h | Hybrid 2000/2010; 819 / 796, no minor or broad groups | 2007; 491 |
| `D12` | 2012-2015 | same | same | 2010; 1,394-1,396 / 820-821 | 2012; 490 (500 in 2015) |
| `D16` | 2016 | same | 12 intervals; under $100.00/h | 2010; 1,394 / 820 | 2012; 500 |
| `D17` | 2017-2018 | same | same | 2010 with 21 detailed replaced by 10 aggregations; 1,376-1,373 / 809-808 | 2017; 450 |
| `D19` | 2019-2020 | same | same | Hybrid 2010/2018; 1,316 / 789 | 2017; 450 |
| `M21` | 2021 | MB3; regression | 12 intervals; under $100.00/h | 2018; 1,396 / 831 | 2017; 450 |
| `M22` | 2022-2024 | same | Reported rates where available (private and local government, May 2020+ panels); under $115.00/h | 2018; 1,395-1,396 / 830-831 | 2022; 444 |
| `M25` | 2025- | same | same collection; percentiles above $115.00/h published | 2018; 1,394 / 830 | 2022; 444 |

Evidence:

| Claim | Backing |
|---|---|
| MB3 from May 2021; ECI ageing through May 2020; reported rates from May 2022; percentiles above the top interval from May 2025 | https://www.bls.gov/oes/oes_ques.htm (fetched 2026-11-11: "With the May 2021 estimates, the OEWS program switched to a new model-based estimation method called MB3"; "For the May 2020 and earlier estimates, wages were updated based on movements in the BLS Employment Cost Index"; "With the May 2022 estimates, OEWS switched to using the reported wage rates, if available"; "beginning with the May 2025 estimates, OEWS began publishing specific wage estimates for many percentiles") |
| Percentile ceiling $90 / $100 / $115 | Lake: max numeric `h_pct90` / `a_pct90` per workbook = 89.99 / 187,180-187,190 (2011-2015), 99.99 / 207,970-207,980 (2016-2021), 114.97-114.99 / 239,140-239,180 (2022-2024), 467.53 / 972,450 (2025). BLS states only the $115 value (`oe.footnote` 5); $90 and $100 are inferred from these maxima |
| 2025 change | Lake: rows with `h_median = '#'` 2,554 (2024) -> 363 (2025); with `h_pct90 = '#'` 13,380 -> 376 |
| MB3 changes what is published | Lake: `tot_emp = '**'` rows 27,263 (2020) -> 15,059 (2021); metro rows with a location quotient 128,393 of 140,051 -> 144,757 of 147,188 |
| SOC and NAICS vintages | Lake: distinct `occ_code` by `o_group`, distinct `naics`+`own_code`, per workbook (figures above). Dates: https://www.bls.gov/opub/hom/oews/history.htm, https://www.bls.gov/oes/notices/2017/changes_2017.htm, https://www.bls.gov/oes/soc_2018.htm |

Area definitions are deliberately not in the code: they do not touch national tables and would add 3 codes
(11 total). Area tables carry `area_vintage` instead (below), also a function of `year`.

| `area_vintage` | May | Lake measurement (codes shared with the previous year / of which same title) |
|---|---|---|
| 2011 | 2011-2014 | 380 metros, 34 divisions, 172 nonmetro |
| 2015 | 2015-2017 | 394-395 metros (363 / 294), 38 divisions, 167 nonmetro (164 / 86) |
| 2018 | 2018-2023 | 395-396 metros (395 / 395: unchanged), no divisions, 134-136 nonmetro (104 / 104) |
| 2024 | 2024- | 393 metros (360 / 294), 137 nonmetro (125 / 111) |

For `metro`, 2015 and 2018 are one set (all 395 codes and titles equal); the column still says 2018 so one
function serves the three area tables. `state` has no `area_vintage` (54 areas in every year).

Guard: the year -> code map carries a last verified year (2025). A later year fails `labels_found` until a
person confirms the release notes, so a new method is never silently labelled `M25`.

## (b) Tables (`lake.data.bls.oews.*`)

| Table | Analyst question | Grain | Key | Raw rows that feed it | Rows 2011-2025 | Rows per year (min-max, 2025) |
|---|---|---|---|---|---:|---|
| `national_occupation` | US wage and employment of an occupation | year x occupation; all industries, all owners | `(year, occupation_code)` | `oesm<YY>all`: `area_type = '1'`, `naics = '000000'` | 20,149 | 819-1,396; 1,394 |
| `national_industry` | Staffing pattern of an industry | year x industry x occupation; each industry as BLS scopes it | `(year, naics_code, occupation_code)` | `area_type = '1'`, not cross-industry, not an ownership slice | 2,229,923 | 79,080-163,405; 152,332 |
| `national_ownership` | Public vs private pay | year x industry x owner x occupation | `(year, naics_code, ownership, occupation_code)` | `naics` in `000001, 999001, 999101, 999201, 999301`; 611xxx / 622xxx with `own_code` 2, 3 or 5 | 285,014 | 10,080-20,140; 20,140 |
| `state` | An occupation in a state over time | year x state x occupation | `(year, state_fips, occupation_code)` | `area_type` 2, 3 | 559,114 | 36,085-37,725; 37,408 |
| `metro` | Metro comparisons | year x metro x occupation | `(year, metro_code, occupation_code)` | `area_type` 4 | 2,175,496 | 138,711-150,176; 150,023 |
| `metro_division` | Parts of large metros, 2011-2017 only | year x division x occupation | `(year, division_code, occupation_code)` | `area_type` 5 | 136,948 | 18,583-20,432; none after 2017 |
| `nonmetro` | Rural balance of a state | year x nonmetro area x occupation | `(year, nonmetro_code, occupation_code)` | `area_type` 6 | 757,298 | 45,308-55,470; 48,689 |
| `series` | The current release as BLS's series, by `series_id` | series x year | `(series_id, year)` | `series`, `data_1_alldata`, `area`, `industry`, `occupation`, `datatype` | 6,023,970 | 2025 only |

The three national tables sum per year to the current `national` (2025: 1,394 + 152,332 + 20,140 =
173,866); `national_occupation` + the four area tables sum to the current `geo` (2025: 237,514). Checked for
all 15 years.

### Columns

Shared by the seven workbook tables, in this order around the table's own columns. Nullable = measure only.

| Column | Type | Null | Notes |
|---|---|---|---|
| `year` | Int16 | no | May reference year |
| `methodology_code` | String | no | section (a); `Literal["D11","D12","D16","D17","D19","M21","M22","M25"]` |
| *table's dimension columns* | | no | below |
| `occupation_code` | String | no | As the workbook writes it: `15-1252`, `00-0000` (joins SOC and O*NET files) |
| `occupation_name` | String | no | The year's own title |
| `occupation_group` | String | no | `Literal["total","major","minor","broad","detailed"]` from `o_group` (`detail` -> `detailed`; 2011 blank -> `detailed`). Replaces `occupation_level`, where total and major were both 0 |
| `employment` | Int64 | yes | |
| `employment_rse_pct` | Float64 | yes | |
| *table's own measures* | Float64 | yes | below |
| `hourly_{mean,p10,p25,median,p75,p90}_wage`, `annual_{...}_wage`, `mean_wage_rse_pct` | Float64 | yes | 13 columns, as today |
| `hourly_wages_top_coded`, `annual_wages_top_coded` | Boolean | no | as today |
| `dd_effective_date`, `dd_as_at_date`, `dd_sourced_at` | Date, Datetime(UTC) x 2 | no | as today |

Per-table columns:

| Table | Dimension columns (all NOT NULL) | Own measures (nullable) |
|---|---|---|
| `national_occupation` | none | none (workbook: `jobs_1000`, `loc_quotient`, `pct_total` filled on 0 national cross-industry rows in every year) |
| `national_industry` | `naics_code` String (workbook `naics`: `31-33`, `541500`, `3250A1`, `999200`); `industry_name`; `industry_level` `Literal["sector","naics3","naics4","naics5","naics6"]` by code shape; `sector_code` (`31-33`), `sector_name` | `pct_of_industry_employment` (`pct_total`; filled on 159,364 of 176,006 national industry rows in 2025, present in all 15 workbooks) |
| `national_ownership` | `naics_code` (`000000` for the five cross-industry slices, else 611xxx / 622xxx); `industry_name` (the all-owner title, no owner suffix); `ownership` `Literal["private","government","federal","state","local"]` | `pct_of_industry_employment` |
| `state` | `state_fips` String(2) (`06`; includes `11`, `66`, `72`, `78`); `state_name` | `employment_per_1000_jobs`, `location_quotient` |
| `metro` | `area_vintage` Int16; `metro_code` String(5) (workbook `area`; CBSA, or NECTA in New England before 2024); `metro_name` | same two |
| `metro_division` | `area_vintage`; `division_code` String(5); `division_name` | same two |
| `nonmetro` | `area_vintage`; `nonmetro_code` String(7) (`3900002`); `nonmetro_name`; `state_fips` (`substr(nonmetro_code, 1, 2)`) | same two |

`national_ownership` mapping (i_group calls the five codes `cross-industry, ownership` from 2017):

| Workbook `naics` / `own_code` | `naics_code` | `ownership` | 2025 `tot_emp`, all occupations |
|---|---|---|---:|
| `000001` | `000000` | `private` | 132,782,040 |
| `999001` | `000000` | `government` | 22,713,690 |
| `999101` / `999201` / `999301` | `000000` | `federal` / `state` / `local` | 2,775,480 / 4,795,000 / 15,143,210 |
| 611xxx, 622xxx with `own_code` 2 / 3 / 5 (12 industries in every year) | `naics` | `state` / `local` / `private` | |

Measured: private + government = `000000` total and federal + state + local = government exactly in 2025
(155,495,730; 22,713,690), within rounding in earlier years (2011: 90 jobs apart). `government` overlaps the
three levels: the one filter this table needs, stated in its DDL comment.

## (c) Current tables

| Current | Fate | Why |
|---|---|---|
| `national` | Dropped; split into `national_occupation`, `national_industry`, `national_ownership` | It holds three populations in one key: the cross-industry row, industries, and ownership slices of both (`000001`, `999x01`, `611002`). A `group by occupation_code` over it adds the cross-industry row, every industry level and every ownership slice together |
| `geo` | Dropped; split into `state`, `metro`, `metro_division`, `nonmetro`; its national rows are `national_occupation` | Divisions overlap metros (2011-2017); national rows carry two always-null measures; state and CBSA codes are buried in one 7-character `geo_area` |
| `industry_code` in `time.series` form (`31--34`, `611002`) | Replaced by `naics_code` + `ownership` in the workbook tables; kept in `series` | Matches `lake.data.bls.qcew` (`31-33`, an ownership column). Ownership stops being a suffix an analyst must know |
| `occupation_level` / `industry_level` integers | Replaced by `Literal` strings | Self-describing; `total` and `major` no longer share 0 |
| V7 | Left as history; V10 drops `national` and `geo` and creates the eight tables | Migrations are append-only |

Unchanged: workbooks as the source of every year, one year per transaction (delete year, insert), merge of
repeated rows by key with `rows_reconcile`, null = "BLS published no number", two top-code flags, names
inlined per year, no crosswalking.

## (d) `series` (time.series, current release)

Long, one row per BLS series, because the series is what `time.series` adds over the workbooks (the wide
values equal the 2025 workbook on every shared cell except last-digit rounding of two measures, per
clean_tables.md section 7).

| Column | Type | Null | Source |
|---|---|---|---|
| `series_id` | String(25) | no | `series.series_id` (= `OE` + `U` + areatype + area + industry + occupation + datatype on all 6,023,970) |
| `year` | Int16 | no | `data_1_alldata.year` (2025 on every row; `period` is `A01` on every row and is not carried) |
| `methodology_code` | String | no | from `year` |
| `area_type` | String | no | `Literal["national","state","metro","nonmetro"]`: `N`, `S`, `M` with `area_code` starting `00` (393), other `M` (135) |
| `area_code`, `area_name` | String | no | 7-character BLS code; `area` |
| `industry_code`, `industry_name` | String | no | BLS series code (`31--34`, `611002`); `industry` |
| `naics_code`, `ownership` | String | no | Decoded as in (b); `ownership` here also takes `"all"`, so the table joins the workbook tables |
| `occupation_code`, `occupation_name` | String | no | Hyphen restored (`15-1252`); `occupation` |
| `measure` | String | no | `Literal` of the 17 clean measure column names, from `datatype_code` |
| `value` | Float64 | yes | `data_1_alldata.value` (already numeric; null on 191,336 rows) |
| `value_status` | String | no | `Literal["published","not_released","top_coded","not_applicable"]` from the data row's footnote: none 5,832,634; `8` 88,052; `5` 4,338; `4` 98,946. `value` is null exactly when status is not `published` (measured) |
| lineage x 3 | | no | of `data_1_alldata` |

- Build: `series` join `data_1_alldata` on `series_id` (1:1 both ways, 0 anti-join rows), dimension names
  joined (0 codes missing in `area`, `industry`, `occupation`). The whole table is replaced in one
  transaction; the checks assert a single `(year, period)`, a unique `series_id`, and value null <=> status.
- Scope measured: 370,172 cells = national x industry 133,373 + national 1,104 + state 37,408 (54 areas) + metro and
  nonmetro 198,287 (528 areas). 15 measures on every cell, 17 on the 235,695 area cells.
- Not carried: `series.footnote_codes` (1, 2, 3: constant per datatype), `series_title`, `seasonal` (`U` on
  every row), `state_code`, `sector_code`, `begin_*` / `end_*` (2025 A01 on every row).

## (e) Risks and rejections

| Risk | Mitigation |
|---|---|
| Eight tables, one build function each | One `_rows` decode parametrised by table as today; per-table dimension expressions in a `Mapping[OewsTable, ...]`; schemas composed from shared column groups |
| `ownership` rule depends on `own_code` for 611 / 622 only | Same shape rule as today (`own_code` drifts elsewhere: `5` for `1235` in 2012, null on 1,154 rows of 2016); `labels_found` fails an unknown code |
| `industry_level` by shape disagrees with `i_group` on 6 industries listed as both 3- and 4-digit (`327000`, `455000`, `484000`, `517000`, `523000`, `531000` in 2025) | Shape wins (`naics3`), as today; documented |
| `series` is 6.0M long rows with inlined names | One transaction of a 6M-row stage; if too heavy, drop the three `*_name` columns first |
| $90 and $100 ceilings are inferred from maxima, not a BLS page | README says "measured"; codes do not depend on the dollar value, only on the year |
| Analysts joining years across a code change | That is the point of the code: `where methodology_code = 'M22'` is a consistent panel; BLS still discourages time-series use |

Rejected:

- **One wide table with `area_type` / `ownership` columns** (the QCEW shape): every query needs three filters to be right.
- **Area definitions inside `methodology_code`**: 11 codes, 3 of them meaningless for national tables.
- **Separate `soc_vintage` / `naics_vintage` columns**: both are constant within a code; the README table carries them.
- **Splitting tables by occupation group or industry level**: 5 x 5 tables; the `Literal` columns and "nothing sums across levels" stay a documented filter.
- **A wide `series` table** (the earlier pivot build): duplicates the 2025 workbook rows, loses `series_id` and the per-value status.
- **Merging `series` into the workbook tables**: owner's requirement 1; also 290 single-child groups and nonmetro `6600001`, `7800001` exist only in the workbook.
- **`metro` + `nonmetro` in one table**: no overlap, but different keys to the outside world (CBSA vs state) and a nonmetro code is not stable across `area_vintage`.
- **A `prim_state` column on `metro`**: 2020+ only and drops multi-state metros from other states.
- **`pct_rpt`**: 2021+ only. **`own_code` as a scope column on `national_industry`**: not clean enough.
- **Top-code ceiling as a column**: constant within `methodology_code`; in the README table.
