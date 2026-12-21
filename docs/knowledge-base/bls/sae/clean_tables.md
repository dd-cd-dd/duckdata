# SAE clean tables: how they are derived

Why `duckdata.data.bls.sae` is nine tables, and the rules that turn the observations of `sm.data.1.AllData` into them.
Column by column they are in the [clean data dictionary](sae_clean_data_dictionary.md) (row counts and date
ranges included); the codes in [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md), what the measures
mean and how BLS revises them in [methodology_and_comparability.md](methodology_and_comparability.md). The build is
`dd_clean/bls/_sae.py`, the DDL `incubator/V13__data_bls_sae_by_question.sql`; patterns shared with the other clean
tables, rejected designs included, are in [clean-table-patterns.md](../../../dev/clean-table-patterns.md).

One table per question an analyst asks, so that a query with no `where` on a "type" column cannot double count
across geographies. Figures are from the 2026-10-20 vintage named in the [README](README.md). Tables are written `sae.<table>`
for short (`sae.state_monthly` is `duckdata.data.bls.sae.state_monthly`); a raw table is written in full.

| Table | Analyst question | Key (unique, non-null) | Raw rows that feed it |
|---|---|---|---|
| `state_monthly` | Jobs, hours and earnings of an industry in a state (50 states, DC, PR `72`, VI `78`), month by month | `(date, state_fips, industry_code)` | `area_code` `00000`, `state_code` not `00`/`99`, `M01`-`M12` |
| `state_annual` | The same, BLS's annual averages | `(year, state_fips, industry_code)` | the same series, `M13` |
| `metro_monthly` | An industry in one of the 393 metropolitan statistical areas (387 U.S. + 6 PR) | `(date, metro_code, industry_code)` | `area_code` ending `0`, not `00000` |
| `metro_annual` | The same, annual averages | `(year, metro_code, industry_code)` | the same series, `M13` |
| `metro_division_monthly` | An industry in one of the 37 metropolitan divisions of 13 large MSAs | `(date, division_code, industry_code)` | `area_code` ending `4` |
| `metro_division_annual` | The same, annual averages | `(year, division_code, industry_code)` | the same series, `M13` |
| `new_york_city_monthly` | An industry in New York City, BLS's one nonstandard area | `(date, industry_code)` | `area_code` `93561` |
| `new_york_city_annual` | The same, annual averages | `(year, industry_code)` | the same series, `M13` |
| `diffusion_index` | How widespread job growth is across the 50 states + DC, or the 387 U.S. MSAs | `(date, universe, span_months)` | `state_code` `00` and `99` (types `21`-`24`) |

When each kind of series begins: [methodology](methodology_and_comparability.md#coverage-over-time).

## The latest data

Every series ends in the same month and footnote `P` is on exactly that month's observations, so `preliminary` is
the latest month on every monthly table; the latest annual averages are the last complete calendar year:

```sql
from duckdata.data.bls.sae.state_monthly where preliminary and industry_level = 'total';  -- 53 rows: total nonfarm per state
from duckdata.data.bls.sae.metro_annual where year = 2025;                                -- 9,977 rows (2026-10-20 upload): the latest annual averages
```

A monthly row holds every measure BLS publishes for its cell. Each release restates every series, so each table is
replaced whole from one raw vintage, and the latest month will be revised once, in the next release
([revisions](methodology_and_comparability.md#revisions)).

## Decisions

| Question | Decision | Why (measured) |
|---|---|---|
| Shape | **One table per geography and grain**: state, metro, metro division and New York City, each monthly and annual, plus `diffusion_index` | The geographies overlap: unadjusted total nonfarm over all 484 areas in 2026-09 is 354,766,700 jobs, 2.2x the 160,096,000 of the 53 statewide units. NYC lies inside division `35614`, so it has its own pair and no table nests geographies |
| Two grains | **Monthly and annual tables** | `M13` is BLS's annual average and not derivable from the months: hours and earnings are weighted ([methodology](methodology_and_comparability.md#annual-averages-m13)). `M13` exists only on unadjusted series, so the annual tables have no adjusted column |
| Partial-year averages | **Null**: an annual measure is null when its series has fewer than 12 monthly values that year | BLS publishes 40 `M13` values averaging 9 or 11 months, unmarked. On all 40 the same row's employment covers 12 months, so a count column would be wrong on the row |
| Seasonal adjustment | **Two columns, `employment_not_seasonally_adjusted` and `employment_seasonally_adjusted`**, not a key column | Only employment is adjusted and every adjusted month has its unadjusted twin (0 exceptions). A key column would add 956,628 rows whose seven other measures are null and make an unfiltered sum count the month twice |
| Which measures | **Eight published level types: `01` U and S, `06`, `02`, `03`, `11`, `07`, `08`, `30`**; the diffusion indexes in their own table. Type `26` stays in raw | `26` recomputes exactly from `employment_seasonally_adjusted` ([left out](#left-out-and-how-to-recompute-it)). Weekly earnings are kept: hours x hourly earnings misses on 3,239 monthly AE and 151 PE rows |
| Units | **Jobs as whole jobs, `bigint`**: `round(value * 1000)` | Every jobs value is a multiple of 0.1 thousand, so the conversion is exact; a bare cast is a job short on 29,875 area values. Hours and dollars stay `double` as published |
| Industry level | **`industry_level`**, hand-kept for 27 codes, by shape for the rest ([decode rules](#decode-rules)) | `duckdata.raw.bls.sae.industry` states no level. It says which rows add up ([using the tables](#using-the-tables)): the ten `supersector` rows sum to total nonfarm, while an unfiltered sum is 6.6x. `sector`, `naics3`, `naics4` are OEWS's values; `ces.*.industry_level` is BLS's numeric display level, a different column under the same name |
| Supersector | **`supersector_code`: the one of the ten summing supersectors a row falls under** | The raw `supersector_code` is the first two digits, which puts 2,073 detail rows of 2026-09 under `10`, `20`, `31`, `32`, `41`, `42` or `43`, codes of no `supersector` row. Totals and aggregates keep their own code (`00`, `05`-`08`) |

## Which raw row lands in which table

The route is a pure function of `series_id` (`SM` + seasonal + state + area + industry + data type), so the build
reads `duckdata.raw.bls.sae.data_1_alldata` alone. The last digit of the area code says the kind: 393 MSAs end in `0`,
the 37 divisions in `4`, NYC `93561` in `1`, the pseudo-area `99999` in `9`.

| Raw rows | Table | Column |
|---|---|---|
| `state_code` `00` or `99` (types `21`-`24`) | `diffusion_index` | `universe` `states` (`00`) / `msas` (`99`); `span_months` 1, 3, 6, 12 from `21`-`24` |
| `area_code` `00000`, other `state_code`, `M01`-`M12` | `state_monthly` | `01` U -> `employment_not_seasonally_adjusted`; `01` S -> `employment_seasonally_adjusted`; `06`, `02`, `03`, `11`, `07`, `08`, `30` (all U) -> their columns |
| the same, `M13` | `state_annual` | the same U columns |
| `area_code` ending `0`, not `00000` | `metro_monthly` / `metro_annual` | as above |
| `area_code` ending `4` | `metro_division_monthly` / `metro_division_annual` | as above |
| `area_code` `93561` | `new_york_city_monthly` / `new_york_city_annual` | as above |
| Type `26`, 3-month average change (537 series, 235,086 values) | none | recomputes exactly ([left out](#left-out-and-how-to-recompute-it)) |
| `value` null (65 rows of `SMU53451040000000001`) | none | fillers with no number and no other measure in those months |
| Partial-year `M13` (40 values: 7 state, 24 metro, 9 division) | the row is kept, the measure null | 21 Puerto Rico total-private AE hours and earnings years from `M04` of 2013 or 2015 (9 months), 19 PE years of 2005 from `M02` (11 months) |
| Footnote `C` (41 values) | the values are kept, the flag is not | mixed within a row ([corrections](methodology_and_comparability.md#corrections)) |

A series on no route, or on two, fails the build. Accounting for the 2026-10-20 upload: the eight area tables hold 9,705,123 non-null measure
values and `diffusion_index` 3,432, together 9,708,555 = 9,943,746 observations - 65 nulls - 235,086 type-26 values -
40 partial-year averages.

## Decode rules

Each rule leaves a code it does not know null, and the `labels_found` check then refuses the table.

| Output | Rule |
|---|---|
| `date` | `year` + `period` `M01`-`M12` parsed `%YM%m`: the first of the month. Any other period fails the parse and the build |
| `employment_not_seasonally_adjusted`, `employment_seasonally_adjusted`, `production_employment` | `round(value * 1000)` as `bigint` |
| `industry_level` | In this order: `00000000` `total`; `05`, `06`, `07`, `08` (as `xx000000`) `aggregate`; `15`, `30`, `40`, `50`, `55`, `60`, `65`, `70`, `80`, `90` `supersector`; `10`, `20`, `31`, `32`, `41`, `42`, `43` `supersector_part`; `90910000`, `90920000`, `90930000`, `90940000` `government_ownership`; any other `90` code `government_detail`; any other `xx000000` code null (a new supersector fails the build); `43400089` (NAICS 48-49) or a code ending `0000` (a NAICS 2-digit sector such as `65620000` Health Care and Social Assistance) `sector`; ending `000` `naics3`; ending `00` `naics4`; else `naics5_6` |
| `supersector_code` | The first two digits, then `10`, `20` -> `15`; `31`, `32` -> `30`; `41`, `42`, `43` -> `40`. Fifteen values: `00`, `05`-`08` and the ten supersectors |
| `universe`, `span_months` | `00` -> `states`, `99` -> `msas`; `21` -> 1, `22` -> 3, `23` -> 6, `24` -> 12 |
| `preliminary` | Footnote `P` on the row's observations (never on some of a row's observations only) |
| Annual measures | The `M13` value, null when the same series has fewer than 12 non-null monthly values that year |
| Names | `state_name` from `duckdata.raw.bls.sae.state`, `metro_name` / `division_name` from `area.area_name`, `industry_name` from `industry`, `supersector_name` from `supersector` by the mapped `supersector_code` (so "Mining, Logging, and Construction" and "Transportation and Utilities", `supersector`'s spellings) |

`naics5_6` is one level because shape cannot tell five digits from six: six of the codes ending in one `0` are
five-digit NAICS industries that are also their own only six-digit industry, and `70722590` is a CES combination of
six-digit industries ([NAICS 2022](https://www.census.gov/naics/)). No two codes of one of `sector`, `naics3`,
`naics4`, `naics5_6` nest (check `levels_disjoint`).

## Null policy

- **Nullable: the measures only, never `employment_not_seasonally_adjusted`.** A null means "BLS publishes no such
  series for this area and industry, or not in this month", and on an annual row also "the year is partial".
  Nothing is filled: a published 0 stays 0 (737 monthly and 53 annual employment values of 10 series, fewer than 50
  jobs), and there is no adjusted value where BLS publishes none.
- **Why the rest are null**: adjusted employment exists for 34 statewide industries and for metro, division and NYC
  total nonfarm only, from 1990; there are no government hours or earnings; metro all-employee hours and earnings
  exist for total private only, production-employee ones for 17 industries; AE hours from 2007, PE from 2001; PE
  employment for 137 series only, and the PE triple is incomplete on 429 rows of 2001-2004, so each column is null on
  its own. Counts per column are in the [clean data dictionary](sae_clean_data_dictionary.md#non-null-values).

## Using the tables

**What adds up.** Within each table the areas do not overlap and adjusted employment is a column, so the one
nesting left is the industry hierarchy, behind `industry_level`. Employment summed for 2026-09 (2026-10-20 upload):

| Table | Unfiltered | `industry_level = 'total'` | `industry_level = 'supersector'` | Against |
|---|---:|---:|---:|---|
| `state_monthly` | 1,056,555,400 (4,162 rows, 6.6x) | 160,096,000 (53) | 160,096,000 (530) | Exact: all 53 units publish all ten supersectors |
| `state_monthly`, adjusted column | 881,118,600 | 160,024,100 | 160,019,400 | 52 of 53 units publish all ten adjusted supersectors, and those 52 sum exactly |
| `metro_monthly` | 791,528,000 (9,977) | 141,046,000 (393) | 138,995,900 (3,479) | The 319 MSAs that publish all ten sum exactly; the other 74 fall short, never over |
| `metro_division_monthly` | 306,852,500 (1,986) | 48,822,800 (37) | 48,624,300 (366) | The 33 divisions that publish all ten sum exactly |
| `new_york_city_monthly` | 32,507,000 (105) | 4,801,900 (1) | 4,801,900 (10) | Exact |
| `state_annual`, 2025 | 1,050,068,600 (4,162) | 159,211,400 (53) | 159,213,300 (530) | Each annual average is rounded on its own: identities hold within 100 jobs, not exactly |

Which levels add up within one area and month:

| `industry_level` | Sum it within itself? | Caveat |
|---|---|---|
| `total` | One row | |
| `supersector` | **Yes, exhaustive** | Equals total nonfarm where all ten are published |
| `government_ownership` | **Yes, where all its parts are published** | Federal + state + local, or federal + `90940000` (total state and local, which replaces the split in 12 areas), equals `90000000`; the [exceptions](methodology_and_comparability.md#how-the-estimates-are-made) are metro months without a federal row |
| `supersector_part`, `sector`, `naics3`, `naics4`, `naics5_6` | **Yes, but partial** | The codes of one level never nest, but detail is not exhaustive, so the sum falls short of the parent |
| `aggregate` | **No** | `05`, `06`, `07`, `08` nest (05 = 06 + 08, 07 = 08 + 90) |
| `government_detail` | **No** | Overlapping constructs, not a partition (`90922000` State excl. Education holds `90922622` State Hospitals): read row by row |

Over every monthly row of the four area tables, 1939-2026, no "Yes" level sums to more than 50 jobs above total
nonfarm in any area-month.

- Never sum two levels with each other, and read a total as its own row: California's 2026-09 `naics3` rows (2026-10-20 upload) sum to
  13,252,600 and its `sector` rows to 10,035,900 against 18,113,700 total nonfarm. The few months where BLS's own
  hierarchy does not add (California `15`, Puerto Rico adjusted) are in
  [methodology](methodology_and_comparability.md#how-the-estimates-are-made).
- Divisions add exactly to their MSA on unadjusted monthly employment (0 differences in 212,703 cells; the map is in
  [identifiers](identifiers_and_crosswalks.md#metropolitan-divisions-and-their-msa)). Adjusted total nonfarm does
  not (5,497 of 5,733 months differ, up to 23,400 jobs: BLS adjusts MSAs and divisions directly), nor do annual
  averages (5,225 of 17,357 cells, up to 200 jobs).
- Metros never add to states, and states are not the nation: the 50 states + DC (`state_fips not in ('72', '78')`)
  sum to 159,034,300 adjusted in 2026-09 against national CES's 159,128 thousand ([reference figures](#figures-a-correct-build-reproduces)).
- Hours and earnings are averages: read the aggregate industry's own row; an average across areas cannot be
  weighted from SAE (no aggregate hours or payrolls are published). `diffusion_index` has no additive measure:
  filter `universe` and `span_months` before reading it.

**Joins to the other datasets.** Match counts measured 2026-11-16 (OEWS May 2011-2025, QCEW 1990 Q1-2026 Q1, CES
1939-01 to 2026-10, SAE to 2026-09). SAE holds all history on the July 2023 area delineations, so area codes match
the other datasets one for one only from 2024; a code that matches earlier can cover other counties. Concepts and
scope differences: [identifiers_and_crosswalks.md](identifiers_and_crosswalks.md#other-datasets).

| From | To | On | Caveat |
|---|---|---|---|
| `state_*` | `oews.state` | `using (state_fips)`; OEWS's `year` is May of that year | All 53 match in every May 2011-2025; OEWS's Guam `66` has no SAE row. OEWS is not a time series ([OEWS](../oews/clean_tables.md)) |
| `metro_*` | `oews.metro` | `using (metro_code)` | 393 of 393 in May 2024-2025; 335 a year in 2011-2014, 358-360 in 2015-2023 (NECTAs `7xxxx`, codes renumbered in 2023) ([OEWS identifiers](../oews/identifiers_and_crosswalks.md)) |
| `metro_division_*` | `oews.metro_division` | `using (division_code)` | OEWS divisions are 2011-2017 only, on older delineations: 17 of 34 codes a year match in 2011-2014, 23 of 38 in 2015-2017, and four that match are smaller areas in SAE (`42644`, `29404`, `35084`, `35614`) |
| `state_*` | `qcew.state_quarterly` / `qcew.state_annual` | `using (state_fips)` (raw QCEW `area_fips` is `state_fips \|\| '000'`) | All 53 match in every year 1990-2025 and 2026 Q1. Compare unadjusted levels only: SAE total nonfarm runs about 1.8% above QCEW's `ownership_code = '0'`, `industry_code = '10'` for the 50 states and DC (157,504,700 against 154,686,369 in 2025-03) |
| `metro_*` | `qcew.msa_quarterly` / `qcew.msa_annual` | `using (metro_code)` (raw QCEW `area_fips` is `'C' \|\| left(metro_code, 4)`) | QCEW uses the delineation of its data year: 393 of 393 match in 2024-2026 Q1, 373 a year in 2013-2023, 344 in 1990-2012, and about 40 matched codes change counties at 2012/2013 and 2023/2024 (Salisbury `41540`). No MSA industry detail from Q3 2025 ([QCEW](../qcew/identifiers_and_crosswalks.md)) |
| `state_monthly` | `ces.monthly` | `(date, industry_code)` and **`ces.monthly.seasonally_adjusted`**: `employment_seasonally_adjusted` against its `true` rows, `employment_not_seasonally_adjusted` against `false` | Without the third condition each SAE row meets two CES rows. 280 of SAE's 308 state codes are CES codes (1,720,794 of 1,829,094 rows match unadjusted); some shared codes are [other industries](identifiers_and_crosswalks.md#ces-national). States do not sum to the nation |
| `state_annual` | `ces.annual` | `(year, industry_code)` | `ces.annual` is unadjusted. 140,467 of 149,303 rows match; the misses are the same 28 codes |
| `metro_*`, `metro_division_*` | HMDA `derived_msa_md` | `metro_code` or `division_code` | Exact from HMDA 2024 only: 380 MSAs and all 37 divisions match (the 13 MSAs with divisions appear in HMDA only as divisions). 2018-2023: 390-394 of HMDA's 410-412 codes |
| `new_york_city_*`, `diffusion_index` | any | none | No counterpart area |

## Checks the build runs

Each is a query of offending rows, run before the write; a failure keeps the previous table.

| Check | Invariant |
|---|---|
| `routed` | Every series of `duckdata.raw.bls.sae.series` and of `data_1_alldata` falls in exactly one route of [which raw row lands in which table](#which-raw-row-lands-in-which-table) |
| `annual_unadjusted` | No adjusted series of the table's route has an `M13` |
| `unique_key` | One row per key (DuckLake cannot enforce UNIQUE) |
| `labels_found` | Only the nullable measures are null: no unknown state, area, industry, span or universe, no cell without unadjusted employment |
| `effective_matches_period` | `dd_effective_date` is the first of the month after `date` (January 1 of `year + 1` on annual rows) |
| `values_reconcile` | Per year and measure, the table holds as many non-null values as raw publishes on its route and they sum to raw's (jobs exactly; hours and dollars within 1e-9); on annual tables only the `M13` values of series with all twelve months |
| `levels_disjoint` | No two codes of one of `sector`, `naics3`, `naics4`, `naics5_6` nest; no area and period publishes `90940000` beside `90920000` or `90930000` |
| `counts_whole` | Every type `01`/`06` value x 1000 is within 1e-3 of an integer |
| `footnote_whole_row` | No row mixes `P` and non-`P` observations |
| `one_vintage` | One `dd_as_at_date` over every observation read |

`values_reconcile` proves counts and sums, not each cell. The accounting identities of [using the tables](#using-the-tables) are reference
figures, not checks: some break on months BLS published, and every annual identity is off by rounding.

## Figures a correct build reproduces

BLS's published figures for the 2026-10-20 vintage (thousands in the source are whole jobs in the tables). They
change with every release:

| BLS figure (source) | Query | Result |
|---|---|---|
| New Jersey +14,900 over the month, adjusted ([state release](https://www.bls.gov/news.release/laus.nr0.htm)) | `select date, employment_seasonally_adjusted from duckdata.data.bls.sae.state_monthly where state_fips = '34' and industry_code = '00000000' and date in ('2026-08-01', '2026-09-01')` | 4,362,500 -> 4,377,400 |
| Texas +154,300 over the year, adjusted (same) | the same, `'48'`, dates `2025-09-01`, `2026-09-01` | 14,307,000 -> 14,461,300 |
| Dallas-Fort Worth-Arlington +43,900 over the year, unadjusted ([metro release](https://www.bls.gov/news.release/metro.nr0.htm)) | `select date, employment_not_seasonally_adjusted from duckdata.data.bls.sae.metro_monthly where metro_code = '19100' and industry_code = '00000000' and date in ('2025-09-01', '2026-09-01')` | 4,308,200 -> 4,352,100 |
| California total private average hourly earnings 41.78 (2025-09), 42.74 (2026-08), 42.58 P (2026-09); 2025 annual average 41.32 ([API, SMU06000000500000003](https://api.bls.gov/publicAPI/v2/timeseries/data/SMU06000000500000003)) | `select date, avg_hourly_earnings, preliminary from duckdata.data.bls.sae.state_monthly where state_fips = '06' and industry_code = '05000000' and date >= '2025-09-01'`; `select avg_hourly_earnings from duckdata.data.bls.sae.state_annual where state_fips = '06' and industry_code = '05000000' and year = 2025` | 41.78; 42.74; 42.58, `preliminary`; 41.32 |
| Diffusion 2026-09: states 49.0 (1 month), 79.4 (12); MSAs 41.9, 62.1 (series `SMS00000000000000021`/`24`, `SMS99999990000000021`/`24`) | `select universe, span_months, diffusion_index from duckdata.data.bls.sae.diffusion_index where preliminary` | states 49.0, 58.8, 74.5, 79.4; msas 41.9, 52.1, 64.1, 62.1 |
| National CES total nonfarm, adjusted, 159,128 P ([API, CES0000000001](https://api.bls.gov/publicAPI/v2/timeseries/data/CES0000000001)): not the sum of states | `select sum(employment_seasonally_adjusted) from duckdata.data.bls.sae.state_monthly where industry_code = '00000000' and date = '2026-09-01' and state_fips not in ('72', '78')` | 159,034,300 (93,700 short; 160,024,100 with PR and VI) |

Also: 0 rows with `employment_not_seasonally_adjusted` null; Dallas 2023-07 total nonfarm 4,191,900 (a bare cast
gives 4,191,899); Puerto Rico total private 2013 annual hours and earnings null (a partial-year `M13` in raw).

## Left out, and how to recompute it

- **Type `26`**, the 3-month average change, recomputes exactly (235,086 of 235,086 values) on statewide `00000000`
  and `05000000` and on metro, division and NYC total nonfarm, in thousands:
  `round((employment_seasonally_adjusted - lag(employment_seasonally_adjusted, 3) over (partition by state_fips,
  industry_code order by date)) / 3000, 1)`.
- **Diffusion indexes** are kept in `diffusion_index` because they rebuild exactly (3,432 of 3,432) only over a
  universe BLS does not document. For a span s, score each unit 100 if its adjusted total nonfarm rose since s
  months earlier, 50 if unchanged, 0 if it fell, and average over the units with both months: `states` over
  `state_monthly` without `72` and `78`; `msas` over `metro_monthly` without the six `%, PR` metros; round to one
  decimal. Over all 431 metro areas only 15 of 429 one-month values match.
- **Partial-year `M13`**: the 40 published values stay in raw (a raw table keeps every upload fetched, so `sae` is
  the [current one](../../../sourcing/bls/README.md#which-upload-is-current)):
  `with sae as (from duckdata.raw.bls.sae.data_1_alldata where dd_sourced_at = (select arg_max(dd_sourced_at,
  (dd_as_at_date, dd_sourced_at)) from (select dd_sourced_at, max(dd_as_at_date) as dd_as_at_date from
  duckdata.raw.bls.sae.data_1_alldata group by all))) select series_id, year, value from sae where period = 'M13' and
  (series_id, year) in (select series_id, year from sae where period <> 'M13' and value is not null group by all
  having count(*) < 12)`.
- **Not carried**: a state column on metro tables (a metro's raw `state_code` is a filing key) and a division's MSA
  (no BLS file gives it); both are in [identifiers](identifiers_and_crosswalks.md#areas).
- **Not in the files at all**: standard errors and significance tests; first-published values; series BLS
  discontinued; SIC-based history before 1990 ([methodology](methodology_and_comparability.md#revisions)).
