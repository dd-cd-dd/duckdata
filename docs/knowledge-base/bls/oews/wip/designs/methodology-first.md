# OEWS clean tables: methodology-first design

Lens: start from what changes the meaning of a number (estimation) and of a key (classification vintage), then cut
tables so each one depends on exactly the vintages it carries. All counts were measured on the lake on 2026-11-11
(`lake.raw.bls.oews.oesm11all..oesm25all`, `series`, `data_1_alldata`); BLS statements are quoted from the
[FAQ](https://www.bls.gov/oes/oes_ques.htm) and the [Handbook history](https://www.bls.gov/opub/hom/oews/history.htm),
both fetched the same day.

## (a) Methodology codes

**Rule: for the official estimates (all four tables) `methodology_code` is a function of the reference year only**,
never of the BLS file a row came from. The
`time.series` row for May 2025 and the workbook row for May 2025 are the same estimate and get the same code. A year
missing from the mapping fails the build (no default), so a new release forces someone to read its technical notes.

| Code | Years | Estimation | Wage ageing of older panels | Wage data | Percentiles in the open top interval |
|---|---|---|---|---|---|
| `DB-INT` | 2011-2020 | Design-based (weighted sample) | Employment Cost Index | 12 intervals | Not published (`#`) |
| `MB3-INT` | 2021 | MB3 model-based: every population unit gets reported or predicted data | Regression on OEWS data | 12 intervals | Not published (`#`) |
| `MB3-RATE` | 2022-2024 | MB3 | Regression | Reported rates where available (May 2020 and later panels), else intervals | Not published (`#`) |
| `MB3-RATE-TOP` | 2025- | MB3 | Regression | Reported rates, else intervals | Published for "many percentiles"; `#` is residual |

Evidence per boundary:

| Boundary | BLS source | Lake measurement |
|---|---|---|
| 2020/2021 | FAQ: "With the May 2021 estimates, the OEWS program switched to a new model-based estimation method called MB3"; "For the May 2020 and earlier estimates, wages were updated based on movements in the BLS Employment Cost Index" | `pct_rpt` column exists from `oesm21all` on, filled on all 166,622 national industry rows of 2021 and on no area row; mean-wage `#` rows jump 186 (2020) to 489 (2021) |
| 2021/2022 | FAQ: from the May 2022 estimates OEWS "switched to using the reported wage rates, if available" for private and local government employers "collected in the May 2020 and later survey panels"; history: "Additional changes to the wage estimation methodology were made with the May 2022 estimates" | Largest published `h_pct90` is 99.99 through 2021 and 114.97 in 2022 (new top interval); rows with a `#` 90th percentile fall 16,918 to 10,976 |
| 2024/2025 | FAQ: "beginning with the May 2025 estimates, OEWS began publishing specific wage estimates for many percentiles" | Largest published `h_pct90`: 114.97 (2024), 467.53 (2025); rows with a `#` 90th percentile: 14,051 to 380 |

A parameter, not a code: the lower bound of the open top interval (what a `#` cell is "at least"). Largest published
hourly / annual percentile per year: 89.99 / 187,190 in 2011-2015, 99.99 / 207,980 in 2016-2021, 114.99 / 239,180 in
2022-2024. So the bound is $90.00 / $187,200, then $100.00 / $208,000, then $115.00 / $239,200 (the last is the text of
`oe.footnote` code 5; the first two are inferred from the maxima and not read from a BLS page). It goes in the README
year table, not in a column.

### Classification vintages (separate columns, because they qualify keys, not numbers)

| Column | On tables | Values | Years | Lake measurement (code set against the previous year) |
|---|---|---|---|---|
| `soc_vintage` | all four | `2000/2010` | 2011 | 819 codes, no minor or broad groups; 9 of 9 probed hybrid-only codes present |
| | | `2010` | 2012-2018 | 2012: +43 -19 detailed; 2017: +10 -21 (the 21-into-10 aggregation, same vintage) |
| | | `2010/2018` | 2019-2020 | 2019: +79 -98 detailed, 789 codes |
| | | `2018` | 2021- | 2021: +72 -30 detailed, 831 codes |
| `naics_vintage` | `industry`, `series` | `2007` | 2011 | `7221xx` present, `7225xx` absent |
| | | `2012` | 2012-2016 | `7225xx` present from 2012 |
| | | `2017` | 2017-2021 | 2017: +14 -64 `naics` codes |
| | | `2022` | 2022- | 2022: +31 -37; 0 of 6 probed pre-2022 codes, 5 of 7 probed 2022 codes |
| `area_vintage` | `area`, `series` | `2000` | 2011-2014 | 380 metros, 34 divisions, 172 nonmetro |
| | | `2010` | 2015-2023 | 2015: +43 -30 area codes, 204 titles changed; 2018: divisions gone, nonmetro 167 to 134 (same vintage, less detail) |
| | | `2020` | 2024- | 2024: +45 -47 area codes; New England metro codes starting `7` (NECTAs): 21 through 2023, 0 from 2024 |

`soc_vintage` is `varchar` (hybrids); `naics_vintage` and `area_vintage` are `smallint` (NAICS year, census year of the
delineations). All are `not null` and come from the same year mapping as the code:

```python
type Methodology = Literal["DB-INT", "MB3-INT", "MB3-RATE", "MB3-RATE-TOP"]
type SocVintage = Literal["2000/2010", "2010", "2010/2018", "2018"]
class Era(NamedTuple):
    methodology_code: Methodology
    soc_vintage: SocVintage
    naics_vintage: Literal[2007, 2012, 2017, 2022]
    area_vintage: Literal[2000, 2010, 2020]
_ERAS: Final[Mapping[int, Era]] = {2011: Era("DB-INT", "2000/2010", 2007, 2000), ...}  # one entry per year, no default
```

README gets two short tables: the four codes above, and one row per run of years (10 runs: 2011, 2012-14, 2015-16,
2017, 2018, 2019-20, 2021, 2022-23, 2024, 2025) giving code, three vintages, top-interval bound and area counts.

## (b) Tables

Four tables in `lake.data.bls.oews`, no row in two of the three workbook tables. Key columns are unique and non-null.

| Table | Grain | Key | Raw source | Depends on |
|---|---|---|---|---|
| `national` | year x ownership x occupation, cross-industry, U.S. | `(year, ownership, occupation_code)` | `oesm<YY>all`, `area_type = '1'` and `naics` in the six ownership domains | method, SOC |
| `industry` | year x industry x occupation, U.S. | `(year, industry_code, occupation_code)` | `oesm<YY>all`, `area_type = '1'`, every other `naics` | method, SOC, NAICS |
| `area` | year x area x occupation, cross-industry | `(year, geo_area, occupation_code)` | `oesm<YY>all`, `area_type <> '1'` (all are `naics = '000000'`: 0 area x industry rows in 15 years) | method, SOC, areas |
| `series` | release year x series | `(year, series_id)` | `series`, `data_1_alldata`, `area`, `industry`, `occupation` | all |

The six ownership domains (identical `naics` in all 15 workbooks; `time.series` codes them as industries):

| `naics` | `ownership` | Rows 2025 (raw) |
|---|---|---:|
| `000000` | `all` | 1,401 |
| `000001` | `private` | 1,385 |
| `999001` | `government` (federal, state, local, incl. schools, hospitals, USPS) | 1,248 |
| `999101` | `federal` | 730 |
| `999201` | `state` | 1,120 |
| `999301` | `local` | 1,171 |

Why this cut and not the current one: each family has its own relative measure, published on every row of that family
and on no row of the others, so the split removes every structural null.

| Workbook column | `national` rows | `industry` rows | `area` rows |
|---|---|---|---|
| `pct_total` (share of industry employment) | absent (15 years; one exception, risks) | a number or `**` on 100% of rows, every year | absent |
| `jobs_1000`, `loc_quotient` | absent | absent | present |

Rows per year (keys after merging the repeated rows of 2017 on; `national` and `area` measured, `industry` =
current `national` table minus the ownership-domain keys):

| Year | national | industry | area | Year | national | industry | area |
|---|---:|---:|---:|---|---:|---:|---:|
| 2011 | 3,910 | 86,069 | 248,591 | 2019 | 6,576 | 159,491 | 225,176 |
| 2012 | 6,922 | 171,410 | 254,168 | 2020 | 6,537 | 158,348 | 221,444 |
| 2013 | 6,958 | 172,172 | 255,343 | 2021 | 7,034 | 163,261 | 232,664 |
| 2014 | 6,939 | 172,899 | 255,167 | 2022 | 7,037 | 165,316 | 234,011 |
| 2015 | 6,917 | 176,427 | 256,598 | 2023 | 6,992 | 166,985 | 235,826 |
| 2016 | 6,945 | 177,614 | 256,320 | 2024 | 7,027 | 167,252 | 236,613 |
| 2017 | 6,858 | 164,431 | 252,871 | 2025 | 7,016 | 166,850 | 236,120 |
| 2018 | 6,838 | 166,055 | 227,944 | | | | |

`series`: 6,023,970 rows for 2025 (370,172 area x industry x occupation cells x 15 or 17 datatypes).

### Columns

`W` below is the shared wage block, unchanged from today, in this order: `hourly_mean_wage`, `hourly_p10_wage`,
`hourly_p25_wage`, `hourly_median_wage`, `hourly_p75_wage`, `hourly_p90_wage`, `annual_mean_wage`, `annual_p10_wage`,
`annual_p25_wage`, `annual_median_wage`, `annual_p75_wage`, `annual_p90_wage`, `mean_wage_rse_pct` (13 x `double`,
nullable), `hourly_wages_top_coded`, `annual_wages_top_coded` (`boolean not null`). `L` is the lineage:
`dd_effective_date date`, `dd_as_at_date timestamptz`, `dd_sourced_at timestamptz`, all `not null`. Nullable = "BLS
published no number for this cell"; nothing else is nullable.

| `national` | Type | Null | Note |
|---|---|---|---|
| `year` | smallint | no | |
| `methodology_code` | varchar | no | |
| `soc_vintage` | varchar | no | |
| `ownership` | varchar | no | `all`, `private`, `government`, `federal`, `state`, `local` |
| `occupation_code` | varchar | no | no hyphen, as today |
| `occupation_name` | varchar | no | |
| `occupation_level` | tinyint | no | 0 total/major, 1 minor, 2 broad, 3 detailed |
| `employment` | bigint | yes | |
| `employment_rse_pct` | double | yes | |
| `W`, `L` | | | |

| `industry` | Type | Null | Note |
|---|---|---|---|
| `year`, `methodology_code`, `soc_vintage` | as above | no | |
| `naics_vintage` | smallint | no | |
| `industry_code`, `industry_name` | varchar | no | `time.series` coding as today (`31--34`, `611002`) |
| `industry_level` | tinyint | no | 2 to 5 only; levels 0 and 1 moved to `national` |
| `sector_code`, `sector_name` | varchar | no | never `00--01` now |
| `occupation_code`, `occupation_name`, `occupation_level` | as above | no | |
| `employment`, `employment_rse_pct` | bigint, double | yes | |
| `employment_share_of_industry_pct` | double | yes | `pct_total`; null only where it is `**` |
| `W`, `L` | | | |

| `area` | Type | Null | Note |
|---|---|---|---|
| `year`, `methodology_code`, `soc_vintage` | as above | no | |
| `area_vintage` | smallint | no | |
| `geo_type` | varchar | no | `state`, `metro`, `metro_division` (2011-2017), `nonmetro`; no `national` |
| `geo_area`, `geo_name` | varchar | no | 7-character code as today |
| `occupation_code`, `occupation_name`, `occupation_level` | as above | no | |
| `employment`, `employment_rse_pct` | bigint, double | yes | |
| `employment_per_1000_jobs`, `location_quotient` | double | yes | no longer structurally null on any row |
| `W`, `L` | | | |

## (c) What happens to the current tables

| Current | Becomes | Why |
|---|---|---|
| `national`, rows with `industry_code` in `000000`, `000001`, `999001`, `999101`, `999201`, `999301` | new `national`, keyed by `ownership` | Cross-industry estimates by ownership are a different product from industry staffing patterns: no `pct_total`, no NAICS dependence |
| `national`, all other rows | `industry` | Gains `employment_share_of_industry_pct` and `naics_vintage` |
| `geo`, `geo_type = 'national'` (1,394 rows in 2025, also in `national`) | dropped; they are `national` with `ownership = 'all'` | Duplicate of rows held elsewhere, and the only rows where the two area measures are structurally null |
| `geo`, all other rows | `area` | Gains `area_vintage` |

V10 drops `national` and `geo` and creates the four tables; `_oews.py` keeps its decode, merge and four checks, with
the row filter and the `cells` mapping per table. The name `national` is reused with a new grain: an old query that
filters `industry_code` fails loudly on the missing column.

## (d) The `time.series` table: `lake.data.bls.oews.series`

Long, one row per series, because that is what `time.series` is and it is the one thing the workbooks cannot give: the
reason a value is missing. The workbook `*` merges two footnotes that `time.series` separates.

| Column | Type | Null | Derivation |
|---|---|---|---|
| `year` | smallint | no | `data_1_alldata.year` (one year, one period `A01` in the lake) |
| `methodology_code`, `soc_vintage`, `naics_vintage`, `area_vintage` | as above | no | `_ERAS[year]` |
| `series_id` | varchar | no | equals `'OE' + seasonal + areatype + area + industry + occupation + datatype` on all 6,023,970 rows |
| `geo_type` | varchar | no | `N` national, `S` state, `M` with `area_code` starting `00` metro (393), else nonmetro (135) |
| `geo_area`, `geo_name` | varchar | no | `series.area_code`, `area.area_name` |
| `industry_code`, `industry_name` | varchar | no | `industry` (444 codes) |
| `occupation_code`, `occupation_name` | varchar | no | `occupation` (1,104 codes) |
| `datatype_code` | varchar | no | `01` to `17` |
| `measure` | varchar | no | The workbook tables' column name for that datatype (`employment`, `hourly_p10_wage`, ...) |
| `value` | double | yes | null if and only if `status <> 'published'` |
| `status` | varchar | no | from `data_1_alldata.footnote_codes`: null `published` (5,832,634), `8` `not_released` (88,052), `5` `top_coded` (4,338), `4` `other_unit_only` (98,946) |
| `L` | | no | of `data_1_alldata` (one value each; the dimension files carry the same `dd_as_at_date`) |

Measured invariants the build can assert: `series` and `data_1_alldata` hold the same 6,023,970 ids, one row each;
every series joins to its area, industry and occupation (0 orphans); `value` is null exactly on the 191,336 footnoted
rows and a row has at most one code. Not carried: `seasonal` (all `U`), `begin_*` / `end_*` (all 2025 `A01`),
`series.footnote_codes` (1, 2, 3: constant per datatype), `sector_code`, `series_title`, `occupation_description`,
display levels. Write: delete the year, insert it, one transaction, so the table accumulates one release per year as
BLS overwrites `time.series`.

## (e) Risks and rejections

| Risk | Detail |
|---|---|
| 2019 `pct_total` anomaly | 1,169 numeric `pct_total` values sit on ownership-domain rows in `oesm19all` only; they are dropped by the split. Which domain was not inspected |
| Top-interval bounds before 2022 | Inferred from the largest published percentile, not read from BLS text |
| `MB3-INT` is one year | Honest (2021 is the only MB3 year on intervals) but a one-year code; merging it into `MB3-RATE` would hide the documented May 2022 wage change |
| Stage size for `series` | 6.0M rows in one transaction against 260k today; not run |
| V10 drops tables | No existing migration drops or alters a data table; DuckLake behaviour not tested here |
| Hand-kept year mapping | `_ERAS` is a literal, not derived from raw. A cheap check can hold it to the data: no published percentile at or above the bound unless the code ends `-TOP`; NECTA codes only before `area_vintage` 2020; `geo_type = 'metro_division'` only through 2017 |

| Rejected | Why |
|---|---|
| One composite code per era (10 codes for 15 years) | Mixes what a number means with what a key means; `national` would change code in 2015 and 2024 for area redefinitions that do not touch it |
| A code that depends on the source file | The workbook and `time.series` publish the same estimates (measures equal on every shared row of 2025 per `clean_tables.md` section 7) |
| Separate codes for the 2016 and 2022 top-interval bounds, the 2017 sample cut, the 2017 SOC aggregation, the 2018 loss of area detail | Parameters or publication detail inside one method or vintage; listed in the README year table |
| Wide `series` table (370,172 rows) | Repeats the workbook tables for 2025 and loses the per-value status |
| `establishments_reporting_pct` (`pct_rpt`) | Exists from 2021 only, so it would be structurally null for every `DB-INT` row; stays in raw |
| A separate `metro_division` table | Same columns as `area`; `geo_type` already isolates the 2011-2017 overlap |
| Dimension or year-reference tables in the lake | Names stay inlined per release; the year table lives in the README and in `_ERAS` |
| Crosswalking vintages, MB3 research estimates for 2015-2020 | Unchanged from today: not fetched, not mapped. If the research files are ever added they are `MB3-INT` rows for those years in their own table |
